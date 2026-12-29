# FBQ-387 — Cross-Book Opening Dispersion, Sharp-vs-Soft Lead-Lag & Schedule-Regime CLV in odds_hist.db

**Verdict: NO EDGE**

## Scope and design
- Read-only `data/odds_hist.db` (`file:...?mode=ro`) prop_lines for NBA/NHL/NFL; Early >6h pre-commence open batch -> Close <1h same-line consensus; main line = line with most distinct books at earliest >6h batch; require nbooks_open >= 2.
- No 2023-24 early (>6h) snapshots exist in any sport. F1 is therefore chronological 2024-25 first-half (train) -> second-half (test) by unique event date; F2 is 2024-25 train -> 2025-26 test. Zero gid/date overlap; Nov 28-29 excluded everywhere.
- Book sharpness ranking (closing-line correlation corr(p_book_open, p_close_consensus), min 20 train pairs) and all imputation/scaling/env-medians are fit strictly on each fold's train data; top-2 sharp books define sharp_minus_consensus.
- Opening microstructure features: logit_p_open, sharp_minus_consensus, max_minus_min, book_iqr, nbooks_open (plus nbooks 2/3/>=4), over/under vig skew, overround, lead_open/open24. Schedule regime: home, own B2B, rest differential, opp B2B, high-total slate and sport-z environment proxy (NBA rolling pace; NHL rolling team/opp GF+GA10; NFL pregame total line).
- Models: (a) CLV model predicts logit(p_close)-logit(p_open) via Ridge(alpha=10) and monotonic LightGBM; (b) outcome model predicts residual outcome over p_open via L2 offset logistic and monotonic LightGBM. Training rows with p_close for CLV; rows with settled y for outcome.
- Metrics: direct signed CLV = sign(pred_delta)*(p_close-p_open)*100c and pred-vs-move correlation; dBrier/dLogLoss vs consensus p_open; hold-to-settlement post-fee taker/maker ROI; pre-tipoff exit ROI (buy at open ask proxy, exit at close no-vig minus 1c/2c spread stress, round-trip taker or maker fee).
- B=1000 game-clustered and date-clustered bootstrap; pre-registered family = 2 candidates x 2 folds x 2 clusters x 10 metrics = 80 tests with BH and Holm correction. DEPLOYABLE FIX: CLV positive (mean signed and corr) and dBrier/dLogLoss negative vs p_open in both F1/F2 with both cluster CIs and BH q<=0.05. EDGE adds a same-policy positive ROI in both folds with both cluster CIs and BH q<=0.05.

## Coverage
- Valid odds rows: 678,533; early >6h rows: 48,394; earliest-batch rows: 24,664; main-line rows: 20,452 (6,273 legs).
- nbooks_open>=2 panel legs: 4,575; with same-line close: 3,894 (85.11%); actual matched: 4,220 (92.24%).

| Sport | Season | Rows | Games | Dates | With close | Matched actual | nbooks=2 | nbooks=3 | nbooks>=4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| americanfootball_nfl | 2024-25 | 67 | 6 | 3 | 31 | 62 | 6 | 7 | 54 |
| americanfootball_nfl | 2025-26 | 1,827 | 95 | 39 | 1,576 | 1,673 | 131 | 311 | 1,385 |
| basketball_nba | 2024-25 | 673 | 36 | 36 | 523 | 612 | 158 | 194 | 321 |
| basketball_nba | 2025-26 | 1,044 | 59 | 59 | 806 | 943 | 222 | 235 | 587 |
| icehockey_nhl | 2024-25 | 181 | 18 | 18 | 181 | 177 | 99 | 52 | 30 |
| icehockey_nhl | 2025-26 | 441 | 35 | 35 | 438 | 424 | 139 | 169 | 133 |
| icehockey_nhl | 2026-27 | 342 | 40 | 14 | 339 | 329 | 91 | 113 | 138 |

## Fold definitions and book sharpness (train-only)
- **F1:** train dates 2024-11-03..2025-02-12 (397 panel rows; 397 settled; 325 CLV pairs); test dates 2025-02-20..2025-04-17 (454 rows; 454 settled; 391 CLV pairs); overlap gid=0, date=0.
  - Train sharpness ranking (closing-line corr): betmgm=0.932(n=165), betonlineag=0.919(n=182), bovada=0.902(n=122), williamhill_us=0.896(n=189), betrivers=0.894(n=31); sharp books used: betmgm, betonlineag; test top-2-absent fallback (next-ranked trained book used)=183/454.
- **F2:** train dates 2024-11-03..2025-04-17 (851 panel rows; 851 settled; 716 CLV pairs); test dates 2025-09-04..2026-04-16 (3,040 rows; 3,040 settled; 2,642 CLV pairs); overlap gid=0, date=0.
  - Train sharpness ranking (closing-line corr): betmgm=0.951(n=344), betonlineag=0.935(n=337), williamhill_us=0.912(n=450), bovada=0.908(n=233), betrivers=0.884(n=51); sharp books used: betmgm, betonlineag; test top-2-absent fallback (next-ranked trained book used)=530/3040.

## Primary walk-forward OOS results
| Candidate | Fold | n test (CLV/scored) | Mean signed CLV c | gid CI | date CI | CLV corr | dBrier | dLogLoss | Hold taker ROI (n) | Hold maker ROI (n) | Exit taker s1 ROI (n) |
|---|---|---:|---:|---|---|---:|---:|---:|---:|---:|---:|
| RidgeLogistic | F1 | 454/454 (clv 391) | 0.1693 | [-0.0614, 0.3972] | [-0.0530, 0.4161] | 0.1039 | -0.00032 | -0.00026 | -0.0939 (113) | -0.0733 (168) | n/a (0) |
| RidgeLogistic | F2 | 3040/3040 (clv 2642) | 0.1742 | [0.0537, 0.2972] | [0.0620, 0.3031] | 0.0740 | -0.00052 | -0.00108 | -0.0424 (619) | -0.0208 (1250) | n/a (0) |
| MonoLightGBM | F1 | 454/454 (clv 391) | 0.2284 | [-0.0293, 0.5008] | [-0.0096, 0.4962] | 0.0967 | 0.02057 | 0.04718 | -0.0744 (335) | -0.0647 (358) | n/a (0) |
| MonoLightGBM | F2 | 3040/3040 (clv 2642) | 0.0778 | [-0.0199, 0.1787] | [-0.0243, 0.1777] | 0.0521 | 0.01248 | 0.02757 | -0.0778 (2060) | -0.0622 (2232) | n/a (0) |

### Multiplicity and gates
- Primary family: planned=80, finite=52, BH q<=0.05=22, Holm p<=0.05=0; min BH q=0.00866, min Holm p=0.10390.
- RidgeLogistic F1: CLV_mean_ok=False, CLV_corr_ok=True, dBrier_ok=False, dLogLoss_ok=False, deployable_fold=False, ROI policies ok={'roi_hold_taker': False, 'roi_hold_maker': False, 'roi_exit_taker_s1': False, 'roi_exit_taker_s2': False, 'roi_exit_maker_s1': False, 'roi_exit_maker_s2': False}.
- RidgeLogistic F2: CLV_mean_ok=True, CLV_corr_ok=True, dBrier_ok=False, dLogLoss_ok=False, deployable_fold=False, ROI policies ok={'roi_hold_taker': False, 'roi_hold_maker': False, 'roi_exit_taker_s1': False, 'roi_exit_taker_s2': False, 'roi_exit_maker_s1': False, 'roi_exit_maker_s2': False}.
- **RidgeLogistic verdict:** deployable_fix=False, edge_historical=False, edge_with_f3_positive=False.
- MonoLightGBM F1: CLV_mean_ok=False, CLV_corr_ok=False, dBrier_ok=False, dLogLoss_ok=False, deployable_fold=False, ROI policies ok={'roi_hold_taker': False, 'roi_hold_maker': False, 'roi_exit_taker_s1': False, 'roi_exit_taker_s2': False, 'roi_exit_maker_s1': False, 'roi_exit_maker_s2': False}.
- MonoLightGBM F2: CLV_mean_ok=False, CLV_corr_ok=False, dBrier_ok=False, dLogLoss_ok=False, deployable_fold=False, ROI policies ok={'roi_hold_taker': False, 'roi_hold_maker': False, 'roi_exit_taker_s1': False, 'roi_exit_taker_s2': False, 'roi_exit_maker_s1': False, 'roi_exit_maker_s2': False}.
- **MonoLightGBM verdict:** deployable_fix=False, edge_historical=False, edge_with_f3_positive=False.

## F3 zero-refit Dec-2026 real Kalshi inventory
- Source: data/real_kalshi_combos.jsonl (read-only) + fs_parlay_forward_legs.parquet; window Dec-2026 placed_at / 2026-27-Dec; filters: single-stat series; non-live; 0<ask<1; 0<=bid<=1; ask-bid<=0.05.
- Total single-stat NBA/NHL legs by series: {'KXNBAPTS': 173, 'KXNBAREB': 153, 'KXNBAAST': 125, 'KXNBA3PT': 167, 'KXNHLPTS': 108, 'KXNHLGOAL': 138}; eligible non-live spread<=0.05: {'KXNBAPTS': 118, 'KXNBAREB': 113, 'KXNBAAST': 88, 'KXNBA3PT': 118, 'KXNHLPTS': 102, 'KXNHLGOAL': 91}; live excluded: {'KXNBAPTS': 44, 'KXNBAREB': 20, 'KXNBAAST': 28, 'KXNBA3PT': 42, 'KXNHLPTS': 6, 'KXNHLGOAL': 47}; spread/price excluded: {'KXNBAPTS': 11, 'KXNBAREB': 20, 'KXNBAAST': 9, 'KXNBA3PT': 7, 'KXNHLPTS': 0, 'KXNHLGOAL': 0}.
- Forward parquet Dec-2026 NBA/NHL counts: {'NBA|assists': 1391, 'NBA|blocks': 15, 'NBA|points': 1855, 'NBA|rebounds': 2036, 'NBA|steals': 47, 'NBA|steals_blocks': 8, 'NBA|threes': 1928, 'NHL|assists': 69, 'NHL|goals': 86, 'NHL|moneyline': 5, 'NHL|points': 308, 'NHL|spread': 7, 'NHL|total': 15}.
- **Zero-refit model status: unavailable.** Dec-2026 real Kalshi legs have no opening cross-book snapshots in data/odds_hist.db (odds_hist NBA ends 2026-04-12; NHL ends 2026-10-21 and only Oct-2026 2026-27 early snapshots exist) and no pregame B2B/rest/high-total regime columns in real_kalshi_combos/forward legs; the opening microstructure + schedule regime model cannot be scored zero-refit on F3. DNP exclusion is also not independently verifiable without a box-score join for these legs.

## Diagnostics
- RidgeLogistic F1 by sport: NBA: n=361 clv=0.254c dBrier=0.0005 hold_taker=-0.144(74) exit_taker_s1=n/a(0); NHL: n=93 clv=-0.103c dBrier=-0.0035 hold_taker=0.002(39) exit_taker_s1=n/a(0); NFL: n=0
  - RidgeLogistic F1 by nbooks_open: nbooks_2: n=127 clv=0.280c hold_taker=0.069(60); nbooks_3: n=142 clv=0.101c hold_taker=-0.385(39); nbooks_ge4: n=185 clv=0.141c hold_taker=0.059(14)
- RidgeLogistic F2 by sport: NBA: n=943 clv=0.341c dBrier=-0.0002 hold_taker=-0.042(229) exit_taker_s1=n/a(0); NHL: n=424 clv=0.076c dBrier=-0.0030 hold_taker=0.018(215) exit_taker_s1=n/a(0); NFL: n=1673 clv=0.114c dBrier=-0.0000 hold_taker=-0.116(175) exit_taker_s1=n/a(0)
  - RidgeLogistic F2 by nbooks_open: nbooks_2: n=451 clv=0.327c hold_taker=-0.077(352); nbooks_3: n=656 clv=0.252c hold_taker=-0.035(130); nbooks_ge4: n=1933 clv=0.116c hold_taker=0.040(137)
- MonoLightGBM F1 by sport: NBA: n=361 clv=0.346c dBrier=0.0198 hold_taker=-0.064(265) exit_taker_s1=n/a(0); NHL: n=93 clv=-0.148c dBrier=0.0234 hold_taker=-0.111(70) exit_taker_s1=n/a(0); NFL: n=0
  - MonoLightGBM F1 by nbooks_open: nbooks_2: n=127 clv=-0.114c hold_taker=0.097(93); nbooks_3: n=142 clv=0.284c hold_taker=-0.263(104); nbooks_ge4: n=185 clv=0.440c hold_taker=-0.050(138)
- MonoLightGBM F2 by sport: NBA: n=943 clv=0.205c dBrier=0.0121 hold_taker=-0.038(678) exit_taker_s1=n/a(0); NHL: n=424 clv=-0.031c dBrier=0.0012 hold_taker=0.008(276) exit_taker_s1=n/a(0); NFL: n=1673 clv=0.042c dBrier=0.0156 hold_taker=-0.124(1106) exit_taker_s1=n/a(0)
  - MonoLightGBM F2 by nbooks_open: nbooks_2: n=451 clv=0.050c hold_taker=-0.158(307); nbooks_3: n=656 clv=0.019c hold_taker=0.019(421); nbooks_ge4: n=1933 clv=0.102c hold_taker=-0.090(1332)

## Limitations and verification
- No 2023-24 early (>6h) snapshots exist, so F1 is a within-2024-25 chronological split (documented dates) and not a season transfer; F1 test is small, so clustered CIs are wide.
- Early snapshots exist only for NBA (points/threes), NHL (SOG), and NFL (all 3 early markets); 2026-27 NHL Oct-2026 early snapshots are excluded from F1/F2.
- Historical opening asks are sportsbook-implied proxies (mean vig-inclusive opening price on main line), not real Kalshi asks; exact Kalshi ceil-fee schedules are applied to both taker and maker stress.
- Pre-tipoff exit ROI selects a side only when CLV-model predicted close probability exceeds opening ask + entry fee; when no row clears (common here because predicted close moves are much smaller than opening vig + fee), n_sel=0 and exit ROI is not estimable.
- NFL total_line is a pregame game-total proxy from shared contract features; NBA/NHL environment proxies use rolling pregame team pace/totals. This is a regime control, not an outcome signal.
- Read-only SQLite URI only on data/odds_hist.db; derived parquet/JSONL read-only; no other DB, recorder, live process, secret, bet, or API call; no raw prediction dumps retained.

## Artifacts
- `fbq387_cross_book_open_dispersion_sharp_soft_leadlag_clv_odds_hist.py`
- `fbq387_cross_book_open_dispersion_sharp_soft_leadlag_clv_odds_hist.json`
- `fbq387_cross_book_open_dispersion_sharp_soft_leadlag_clv_odds_hist.md`
