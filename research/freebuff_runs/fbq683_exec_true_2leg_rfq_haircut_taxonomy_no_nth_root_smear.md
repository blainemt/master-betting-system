# FBQ-683_exec_true_2leg_rfq_haircut_taxonomy_no_nth_root_smear

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## 1. Objective & guardrails

- True 2-leg and 3-leg Kalshi RFQ quote anatomy only (zero 4+ leg nth-root smearing; zero naive same-player `pA*pB` claims; true quotes + Gaussian-copula fair-correlation markup only).
- Strictly read-only inputs; `data/odds_hist.db` opened `?mode=ro` audit only (zero writes); `shadow_quotes.db` placeholder not opened (0-byte/offloaded); maker sim uses `fbq404_work/shadow_sim.parquet` + `maker_fill_simulator.py`.
- CoS-064: `translated_main_fair` used **0** rows; historical F1/F2 uses real-vig `consensus_main` / `book_contract` / `book_game_contract`; F3 uses real Kalshi asks/mids from `quote_time_log` + `results.jsonl`; ET `slate_date` via UTC->America/New_York; Nov 28-29 excluded; spread <= 0.05; exact ceil taker fees; DNP excluded.

## 2. Data coverage & gate

- Global F3 coverage: quote files=520, quote rows=3,012,304, Dec ET dates=20 (2026-12-03..2026-12-25), valid ticker-sides=58,867, unique tickers=29,550, gate=True.
- Historical real-vig rows after filters: 130,934; `translated_main_fair` excluded rows: 631,421; Nov 28-29 excluded rows: 3,262; bid/ask/fair filters: main lines only, side=YES, spread not applicable (sportsbook real-vig fair vs ask separately).
- `odds_hist.db` read-only audit: {"path": "data/odds_hist.db", "opened_mode_ro": true, "exists": true, "tables": ["events", "ledger", "prop_lines", "runs"], "prop_lines_rows": 689912, "events_rows": 7275, "ledger_rows": 4120, "runs_rows": 20}
- `shadow_quotes.db` exists=True, size=0 bytes (empty placeholder; not opened); `shadow_sim.parquet` present=True.

## 3. True 2/3-leg RFQ quote anatomy (zero nth-root smearing)

- Unique quote records (all sources, including Nov 28-29 excluded): 6; December not-excluded unique quotes: 4.
- By leg count: {"2": 1, "3": 3}; same-game vs cross-game: {"same_game": 0, "cross_game": 4}; cells: {"cbb|2|cross": 1, "NBA|3|cross": 3}; unique leg-sets after collapsing retry RFQ IDs: all=6, Dec not-excluded=4.
- True same-game 2/3-leg quotes in primary logs: **0** (cannot identify a same-game RFQ haircut from primary quotes; same-game fair-correlation is then modelled from real-vig/F3 single-leg panels).
- Quote-time-log mid cross-join complete for 1 December quote(s); outcome known for 1. `quote_time_log` starts 2026-12-03T06:10Z, so Dec-1 and Nov-29 quotes have no simultaneous mids; Dec-3 QDa 2-leg does (nearest snapshot 2026-12-03T18:38:01Z, ~722s after quote; both legs matched; vs mid markup 2.327%).

| tag | n | sport | same_game | ts UTC | posted_mult | posted px | product asks | vs ask product % | vs cal_joint % | vs mid % | qtl legs | hit | net ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| alt_LAC89_UTA91 | 2 | NBA | False | 2026-11-29T06:02:02.470117+00:00 | 1.0851 | 0.9216 | 0.9216 | -0.003 | - | - | 0/2 | None | - |
| base_GSW91_UTA91 | 2 | NBA | False | 2026-11-29T06:02:02.470117+00:00 | 1.0739 | 0.9312 | 0.9312 | -0.002 | - | - | 0/2 | None | - |
| T1b | 3 | NBA | False | 2026-12-01T23:39:02+00:00 | 1.1800 | 0.8475 | - | - | 0.048 | - | 0/3 | None | - |
| T2b | 3 | NBA | False | 2026-12-01T23:39:04+00:00 | 1.1800 | 0.8475 | - | - | 0.740 | - | 0/3 | None | - |
| T3b | 3 | NBA | False | 2026-12-01T23:39:06+00:00 | 1.3600 | 0.7353 | - | - | -0.953 | - | 0/3 | None | - |
| QDa | 2 | cbb | False | 2026-12-03T18:25:59+00:00 | 1.3700 | 0.7299 | 0.7298 | 0.017 | 0.017 | 2.327 | 2/2 | 0 | -1.0000 |

- Supplementary `data/live_snipe/combos_*.jsonl` audit (descriptive only, pre-quote-log): files=8, 2/3-leg rows=3.

## 4. Historical F1/F2 walk-forward benchmark (real-vig only)

- Historical combos after deterministic capped generation: 19,961 (cells: {"NBA|2|cross": 1803, "NBA|2|same": 1800, "NBA|3|cross": 5, "NBA|3|same": 1800, "NCAAB|2|cross": 1487, "NCAAB|2|same": 1200, "NCAAB|3|cross": 1478, "NCAAB|3|same": 1200, "NFL|2|cross": 1855, "NFL|2|same": 1800, "NFL|3|cross": 25, "NFL|3|same": 1800, "NHL|2|cross": 108, "NHL|2|same": 1800, "NHL|3|same": 1800}).
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; NCAAB has 2024-25/2025-26 only (F1 train unavailable, F2 valid). Zero gid overlap verified=True.
- Historical Kalshi mid available: **False**; therefore mandatory dual-baseline (B1_market_close AND Kalshi mid) is **unverifiable** in F1/F2 (same limitation as prior FBQ studies).
- Fitted fair-correlation rho cells: {"F1": {"NBA|2|False": {"rho": -0.04999999999999949, "n_train": 600, "train_ll": -323.80453142287485}, "NBA|2|True": {"rho": 0.1500000000000007, "n_train": 600, "train_ll": -344.8585499698806}, "NBA|3|True": {"rho": 0.10000000000000064, "n_train": 600, "train_ll": -244.63945486797584}, "NFL|2|False": {"rho": 0.20000000000000073, "n_train": 620, "train_ll": -363.1782167790162}, "NFL|2|True": {"rho": 0.4000000000000009, "n_train": 600, "train_ll": -370.4687487104321}, "NFL|3|True": {"rho": -0.09999999999999953, "n_train": 600, "train_ll": -246.30350941122668}, "NHL|2|False": {"rho": -0.04999999999999949, "n_train": 108, "train_ll": -57.54519832703324}, "NHL|2|True": {"rho": -0.34999999999999976, "n_train": 600, "train_ll": -283.82691418497024}, "NHL|3|True": {"rho": 5.551115123125783e-16, "n_train": 600, "train_ll": -177.05816470317106}}, "F2": {"NBA|2|False": {"rho": -0.34999999999999976, "n_train": 1202, "train_ll": -582.6590026871193}, "NBA|2|True": {"rho": 0.1500000000000007, "n_train": 1200, "train_ll": -694.5174181198009}, "NBA|3|True": {"rho": 0.10000000000000064, "n_train": 1200, "train_ll": -498.25900442477575}, "NCAAB|2|False": {"rho": 0.10000000000000064, "n_train": 745, "train_ll": -438.7144334305843}, "NCAAB|2|True": {"rho": 0.4000000000000009, "n_train": 600, "train_ll": -390.0878851118001}, "NCAAB|3|False": {"rho": 5.551115123125783e-16, "n_train": 742, "train_ll": -362.3278863227104}, "NCAAB|3|True": {"rho": -0.19999999999999962, "n_train": 600, "train_ll": -309.4870144158358}, "NFL|2|False": {"rho": -0.04999999999999949, "n_train": 1240, "train_ll": -683.8237200479975}, "NFL|2|True": {"rho": 0.3000000000000008, "n_train": 1200, "train_ll": -724.9353994896808}, "NFL|3|False": {"rho": 0.0, "n_train": 19, "note": "n<50"}, "NFL|3|True": {"rho": 5.551115123125783e-16, "n_train": 1200, "train_ll": -447.5706573395038}, "NHL|2|False": {"rho": -0.04999999999999949, "n_train": 108, "train_ll": -57.54519832703324}, "NHL|2|True": {"rho": -0.24999999999999967, "n_train": 1200, "train_ll": -599.760495256633}, "NHL|3|True": {"rho": 5.551115123125783e-16, "n_train": 1200, "train_ll": -395.0346024327881}}}

| fold | model | baseline | n | dBrier | CI gid | p gid | dLogLoss | CI gid | p gid |
|---|---|---|---|---|---|---|---|---|---|
| F1 | M_CORR | B1_market_close | 7,528 | 0.00034 | [-0.00056, 0.00126] | 0.4378 | 0.00079 | [-0.00175, 0.00338] | 0.5127 |
| F1 | M_LOGIT | B1_market_close | 7,528 | 0.00903 | [0.00608, 0.01227] | 0.0010 | 0.02347 | [0.01585, 0.03172] | 0.0010 |
| F2 | M_CORR | B1_market_close | 7,505 | 0.00012 | [-0.00100, 0.00122] | 0.8216 | 0.00035 | [-0.00281, 0.00361] | 0.8166 |
| F2 | M_LOGIT | B1_market_close | 7,505 | -0.00091 | [-0.00206, 0.00028] | 0.1349 | -0.00244 | [-0.00579, 0.00102] | 0.1649 |

### Creative t2735u causal/PBP feature WF screens (pooled F1+F2 OOS)

| feature | n | dBrier vs base | CI gid | p gid | dLogLoss vs base | direction/notes |
|---|---|---|---|---|---|---|
| t2735u_shared_pace_total | 15,033 | -0.00000 | [-0.00000, 0.00000] | - | -0.00000 | pooled F1+F2 OOS logistic add-on vs base logistic |
| t2735u_same_team_usage_sum | 15,033 | 0.00017 | [0.00010, 0.00023] | - | 0.00052 | pooled F1+F2 OOS logistic add-on vs base logistic |
| t2735u_same_player_prob_gap | 15,033 | 0.00055 | [0.00040, 0.00071] | - | 0.00182 | pooled F1+F2 OOS logistic add-on vs base logistic |
| t2735u_blowout_risk_spread | 15,033 | 0.00043 | [0.00030, 0.00056] | - | 0.00128 | pooled F1+F2 OOS logistic add-on vs base logistic |
| t2735u_rest_disparity | 15,033 | 0.00029 | [0.00017, 0.00040] | - | 0.00090 | pooled F1+F2 OOS logistic add-on vs base logistic |
| t2735u_leg_prob_entropy | 15,033 | -0.00002 | [-0.00004, -0.00001] | - | -0.00008 | pooled F1+F2 OOS logistic add-on vs base logistic |
| t2735u_toi_stack | 15,033 | -0.00025 | [-0.00034, -0.00016] | - | -0.00071 | pooled F1+F2 OOS logistic add-on vs base logistic |
| t2735u_pp_stack | 15,033 | -0.00005 | [-0.00011, 0.00001] | - | -0.00015 | pooled F1+F2 OOS logistic add-on vs base logistic |
| t2735u_market_diversity | 15,033 | -0.00067 | [-0.00092, -0.00044] | - | -0.00154 | pooled F1+F2 OOS logistic add-on vs base logistic |
| t2735u_vig_overround | 15,033 | 0.00148 | [0.00108, 0.00192] | - | 0.00533 | pooled F1+F2 OOS logistic add-on vs base logistic |
| t2735u_prob_dispersion | 15,033 | 0.00058 | [0.00043, 0.00075] | - | 0.00179 | pooled F1+F2 OOS logistic add-on vs base logistic |
| t2735u_pace_x_samegame | 15,033 | 0.00034 | [0.00016, 0.00053] | - | 0.00111 | pooled F1+F2 OOS logistic add-on vs base logistic |

## 5. F3 Dec-2026 real-Kalshi panel & fair-correlation markup

- Single-leg panel (nearest T-60, side=YES, pregame, ask_valid, spread<=0.05, 0<bid<ask<1, ET date, Dec-2026, Nov 28-29 excluded): 8,414 legs, 18 ET dates, 855 gids; DNP excluded: injury Out=0, box DNP=0; box-unmatched player rows before main-line filter=297 (tagged; final panel retains 116); main-line rows=8,414.
- Series in F3 panel: {"KXNHLPTS": 1811, "KXNBAPTS": 1447, "KXNBAREB": 1401, "KXNBAAST": 1239, "KXNBA3PT": 1232, "KXNCAAMBSPREAD": 644, "KXNCAAMBTOTAL": 640}; panel dates=18 (global F3 quote/results coverage=20 dates; dates without settled main-line quotes in the available 7 series are excluded by data availability); F3 combo rows: 12,097 (cells: {"NBA|2|cross": 1800, "NBA|2|same": 1744, "NBA|3|same": 872, "NCAAB|2|cross": 1814, "NCAAB|2|same": 637, "NCAAB|3|cross": 1811, "NHL|2|cross": 1810, "NHL|2|same": 762, "NHL|3|cross": 55, "NHL|3|same": 792}).
- F3 baseline note: Kalshi yes/no quotes are complementary (`yes_mid + no_mid = 1`), so side devig fair equals the raw Kalshi mid; B1_devig and Kalshi mid are mathematically the same F3 baseline. Historical F1/F2 Kalshi mid remains unavailable.
- Real 2/3-leg combo asks available: **False** (primary true quote sources contain zero same-game and only one Dec-3 2-leg cross-game fill); F3 combo prices are constructed fair-correlation markup = `p_model * (1 + markup_cell)` from true quotes, with exact ceil taker fee. Therefore F3 taker ROI is a counterfactual pricing diagnostic, not a real-ask ROI claim.
- Markup map vs fair-correlation/mid: {"2|cross_game": 0.02326560690599022, "3|cross_game": 0.00048060440112385194, "2|same_game_fallback": 0.02326560690599022, "3|same_game_fallback": 0.00048060440112385194, "note": "2-leg from Dec-3 QDa quote vs QTL mid; 3-leg from Dec-1 forced 3-leg posted vs cal_joint; same-game true quotes n=0 so cross-game fallback used."}

| cell | model | baseline | n | dBrier | CI gid | p gid | dLogLoss | CI gid | p gid |
|---|---|---|---|---|---|---|---|---|---|
| ALL | M_CORR | p_B1 | 12,097 | 0.00009 | [-0.00025, 0.00043] | 0.6257 | -0.00017 | [-0.00136, 0.00102] | 0.7596 |
| ALL | M_CORR | p_Kalshi_mid | 12,097 | 0.00009 | [-0.00025, 0.00043] | 0.6257 | -0.00017 | [-0.00136, 0.00102] | 0.7596 |
| ALL | M_LOGIT_COMMON | p_B1 | 12,097 | 0.00101 | [0.00024, 0.00176] | 0.0140 | 0.00296 | [0.00088, 0.00496] | 0.0100 |
| ALL | M_LOGIT_COMMON | p_Kalshi_mid | 12,097 | 0.00101 | [0.00024, 0.00176] | 0.0140 | 0.00296 | [0.00088, 0.00496] | 0.0100 |
| same_game | M_CORR | p_B1 | 4,807 | 0.00016 | [-0.00031, 0.00062] | 0.5117 | 0.00043 | [-0.00126, 0.00215] | 0.6107 |
| same_game | M_CORR | p_Kalshi_mid | 4,807 | 0.00016 | [-0.00031, 0.00062] | 0.5117 | 0.00043 | [-0.00126, 0.00215] | 0.6107 |
| same_game | M_LOGIT_COMMON | p_B1 | 4,807 | 0.00115 | [-0.00021, 0.00251] | 0.1049 | 0.00331 | [-0.00051, 0.00702] | 0.0850 |
| same_game | M_LOGIT_COMMON | p_Kalshi_mid | 4,807 | 0.00115 | [-0.00021, 0.00251] | 0.1049 | 0.00331 | [-0.00051, 0.00702] | 0.0850 |
| cross_game | M_CORR | p_B1 | 7,290 | 0.00005 | [-0.00050, 0.00062] | 0.8816 | -0.00057 | [-0.00234, 0.00129] | 0.5297 |
| cross_game | M_CORR | p_Kalshi_mid | 7,290 | 0.00005 | [-0.00050, 0.00062] | 0.8816 | -0.00057 | [-0.00234, 0.00129] | 0.5297 |
| cross_game | M_LOGIT_COMMON | p_B1 | 7,290 | 0.00091 | [0.00016, 0.00166] | 0.0240 | 0.00274 | [0.00071, 0.00470] | 0.0100 |
| cross_game | M_LOGIT_COMMON | p_Kalshi_mid | 7,290 | 0.00091 | [0.00016, 0.00166] | 0.0240 | 0.00274 | [0.00071, 0.00470] | 0.0100 |
| 2leg | M_CORR | p_B1 | 8,567 | 0.00018 | [-0.00032, 0.00066] | 0.5067 | -0.00013 | [-0.00186, 0.00160] | 0.8696 |
| 2leg | M_CORR | p_Kalshi_mid | 8,567 | 0.00018 | [-0.00032, 0.00066] | 0.5067 | -0.00013 | [-0.00186, 0.00160] | 0.8696 |
| 2leg | M_LOGIT_COMMON | p_B1 | 8,567 | 0.00140 | [0.00055, 0.00233] | 0.0010 | 0.00398 | [0.00166, 0.00646] | 0.0010 |
| 2leg | M_LOGIT_COMMON | p_Kalshi_mid | 8,567 | 0.00140 | [0.00055, 0.00233] | 0.0010 | 0.00398 | [0.00166, 0.00646] | 0.0010 |
| 3leg | M_CORR | p_B1 | 3,530 | -0.00011 | [-0.00032, 0.00009] | 0.2699 | -0.00027 | [-0.00090, 0.00032] | 0.3818 |
| 3leg | M_CORR | p_Kalshi_mid | 3,530 | -0.00011 | [-0.00032, 0.00009] | 0.2699 | -0.00027 | [-0.00090, 0.00032] | 0.3818 |
| 3leg | M_LOGIT_COMMON | p_B1 | 3,530 | 0.00005 | [-0.00097, 0.00102] | 0.9115 | 0.00050 | [-0.00222, 0.00308] | 0.6777 |
| 3leg | M_LOGIT_COMMON | p_Kalshi_mid | 3,530 | 0.00005 | [-0.00097, 0.00102] | 0.9115 | 0.00050 | [-0.00222, 0.00308] | 0.6777 |

| F3 pricing arm | n | dates | ask mean | hit rate | taker ROI net | CI gid | CI date |
|---|---|---|---|---|---|---|---|
| ALL/fair_corr_markup | 12,097 | 18 | 0.1401 | 0.1399 | -0.0865 | [-0.1524, -0.0211] | [-0.1747, 0.0354] |
| ALL/fair_no_markup | 12,097 | 18 | 0.1377 | 0.1399 | -0.0713 | [-0.1385, -0.0049] | [-0.1614, 0.0530] |
| same_game/fair_corr_markup | 4,807 | 18 | 0.1527 | 0.1496 | -0.0995 | [-0.1835, -0.0167] | [-0.1872, -0.0034] |
| cross_game/fair_corr_markup | 7,290 | 17 | 0.1318 | 0.1335 | -0.0767 | [-0.1640, 0.0126] | [-0.1877, 0.1288] |
| 2leg/fair_corr_markup | 8,567 | 18 | 0.1504 | 0.1496 | -0.0860 | [-0.1517, -0.0189] | [-0.1715, 0.0272] |
| 3leg/fair_corr_markup | 3,530 | 18 | 0.1152 | 0.1161 | -0.0881 | [-0.1927, 0.0191] | [-0.1981, 0.0832] |

## 6. Maker fill-conditional diagnostic

- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: rows=9989, ET dates=10 (2026-12-08..2026-12-21; <15 dates -> diagnostic only), gids=435; sports={"NBA": 5536, "NCAAB": 3889, "NHL": 564}.

| cell | limit | fill rate | y_fill | y_all | adverse_vs_all | ROI fill ceil | CI gid | CI date |
|---|---|---|---|---|---|---|---|---|
| ALL|bid | bid | 0.1261 | 0.5270 | 0.5057 | 0.0213 | -0.0097 | [-0.0611, 0.0410] | [-0.0493, 0.0323] |
| ALL|bid1c | bid1c | 0.2511 | 0.5104 | 0.5057 | 0.0047 | -0.0178 | [-0.0523, 0.0162] | [-0.0449, 0.0119] |
| NBA|bid | bid | 0.1223 | 0.5362 | 0.5004 | 0.0358 | -0.0361 | [-0.0951, 0.0155] | [-0.1041, 0.0242] |
| NBA|bid1c | bid1c | 0.2666 | 0.5156 | 0.5004 | 0.0152 | -0.0292 | [-0.0678, 0.0106] | [-0.0665, 0.0071] |
| NCAAB|bid | bid | 0.1250 | 0.5494 | 0.5140 | 0.0354 | 0.0521 | [-0.0511, 0.1490] | [-0.0398, 0.1547] |
| NCAAB|bid1c | bid1c | 0.2193 | 0.5205 | 0.5140 | 0.0065 | 0.0102 | [-0.0549, 0.0744] | [-0.0638, 0.0771] |
| NHL|bid | bid | 0.1720 | 0.3505 | 0.5000 | -0.1495 | -0.1532 | [-0.3181, 0.0148] | [-0.3316, -0.0425] |
| NHL|bid1c | bid1c | 0.3174 | 0.4190 | 0.5000 | -0.0810 | -0.0602 | [-0.1868, 0.0535] | [-0.2635, 0.0195] |

## 7. Formal tests & multiplicity

- Total formal cells: 45; BH q<=0.05 gid=15, date=10; Holm gid=12, date=7. Full table in JSON.
- e-values / FFT diagnostic: {"fft_pmf_checked_rows": 2000, "fft_max_abs_diff_vs_product": 1.1102230246251565e-16, "evalue_brier_improvement": {"log_evalue": -0.011421852203643883, "log10_evalue": -0.0049604473851570345, "e_pvalue": 1.0, "lambda": 0.01}, "mean_dbrier_improvement": -9.332903904839539e-05, "evalue_hit_minus_ask": {"log_evalue": -0.08924180339711679, "log10_evalue": -0.038757222770462695, "e_pvalue": 1.0, "lambda": 0.01}}

## 8. Frozen evaluator + blind recompute

- Primary F3 rows: 12097 rows, 18 dates; frozen_evaluator metrics: {"n": 12097, "n_priced": 12097, "hit_rate": 0.1398693891047367, "roi_pre_fee": -0.025641673104764895, "roi_post_fee": -0.08449380484023954, "p_value_roi_post_fee_le0": 0.9035482258870565, "brier_model": 0.1006887883058572, "brier_market": 0.10066202905526331, "brier_skill_vs_market": -0.0002658326167774838, "log_loss": 0.3316088884388734}
- blind_recompute: {"result": "REPRO_OK_NO_EDGE", "tol": 0.01, "n_recomputed": 12097, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-25)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 12097, "claimed": 12097.0, "units": "count", "recomputed": 12097, "diff": 0.0, "status": "MATCH"}, {"claim_path": "hit_rate", "metric": "hit_rate", "claimed_raw": 0.1398693891047367, "claimed": 0.1398693891047367, "units": "fraction", "recomputed": 0.1398693891047367, "diff": 0.0, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": -0.08449380484023954, "claimed": -0.08449380484023954, "units": "fraction", "recomputed": -0.084493804840
- Temp prediction CSV/JSON files were deleted after evaluation (no prediction dumps remain).

## 9. Gates & verdict

- EDGE=False, DEPLOYABLE_FIX=False, verdict=**NO EDGE**.
- Reasons: True 2/3-leg RFQ quote sample is tiny and contains zero same-game quotes; historical Kalshi mid is unavailable before 2026-12-03, so the mandatory dual-baseline (B1_market_close AND Kalshi mid) cannot be certified on F1/F2; F3 combo prices are constructed fair-correlation markup (no real 2/3-leg combo asks); maker shadow cache covers 10 dates (<15) and is single-leg only; no formal cell passed BH q<=0.05 with improving sign, clustered CI and required dual-baseline/F3-15-date gates (the few significant cells are negative-underperformance or creative-add-on diagnostics that fail the gate).

## 10. Artifacts & limitations

- Script: `research/freebuff_runs/fbq683_exec_true_2leg_rfq_haircut_taxonomy_no_nth_root_smear.py`
- Report: `research/freebuff_runs/fbq683_exec_true_2leg_rfq_haircut_taxonomy_no_nth_root_smear.md`
- Metrics: `research/freebuff_runs/fbq683_exec_true_2leg_rfq_haircut_taxonomy_no_nth_root_smear.json`
- Limitations: (1) true 2/3-leg RFQ quote sample is extremely small (same-game n=0), so the exact same-game vs cross-game haircut cannot be estimated from quotes alone; (2) historical Kalshi mid is absent before 2026-12-03, so strict dual-baseline F1/F2 comparison is unverifiable; (3) F3 2/3-leg combo prices are fair-correlation markup constructions, not real 2/3-leg RFQ asks; (4) shadow maker cache covers 10 ET dates (<15) and single-leg rows only; (5) box-unmatched player prop rows are tagged and retained in the panel (sensitivity caveat), and no matched DNP rows survive the quote filters.
