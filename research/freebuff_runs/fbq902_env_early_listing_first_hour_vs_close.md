# FBQ-902: NBA/NHL/NFL Kalshi first-snapshot ask vs close and outcome — is early listing mispriced?

Research only. Zero live wiring. Read-only derived parquets/JSON and read-only SQLite (`odds_hist.db` via `file:...?mode=ro`, `PRAGMA query_only=ON`); no bets/orders/RFQs/APIs/secrets. Exact taker fee `ceil(7*p*(1-p)*100)/100`, spread<=0.05, DNP excluded, America/New_York ET slate_date from UTC `game_start_utc`, `translated_main_fair=0`, no maker-ROI claims.

Generated: 2026-12-29T00:10:19.234361+00:00

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

- **Confidence:** HIGH for NO EDGE: first-snapshot asks are only weakly miscalibrated versus close (close-first Brier gain +0.0018) and the close drift is mostly unpredictable from pre-entry features; no OOS fee-adjusted ROI cell survives clustered CI + BH/Holm and no model beats Kalshi mid or B1 close.
- **Gates:** B1_market_close=AVAILABLE_PARTIAL (2039/22691 test outcome rows matched, <50% coverage -> dual-baseline gate not fully satisfied), F3 full quote_time_log+results.jsonl coverage=True (33,736 joined legs / 27 ET dates); Dec game-line results.jsonl joins=0 (outcomes from games tables, games date-vs-ET mismatches=0); panel=32,744 settled tickers / 24 ET dates (train 8 dates, test 16 dates, zero game overlap).

## 0. Strongest counterargument first

- **The first snapshot is not the listing price.** The ten-minute Kalshi quote log begins 2026-12-03T06:18Z and has an overnight recorder gap; 417 tickers are left-censored at data start and many markets were already open hours before the first logged snapshot. The earliest observed pregame ask is therefore a *late* open, so any true listing mispricing is likely attenuated toward zero.
- **Early drift is mostly news/time, not a tradeable signal.** First-to-close mid moves average only a few cents (mean abs drift by market type: moneyline=2.51c, spread=2.41c, total=2.99c, prop=2.47c); spreads are wider early, and the exact taker fee is 1.0-1.7c at typical prices. The realized close move cannot be known at first-snapshot entry, and pre-entry features explain little of it.
- **Market-close baseline dominates.** The model does not beat Kalshi mid or the real-vig B1 close on Brier/log-loss: RESID_FIRST first-mid Brier 0.14688 vs 0.14609 (logloss 0.46048 vs 0.45754); close-mid Brier 0.14531; B1 close subset (n=1,696) Brier 0.23044 vs 0.22667.

## 1. Verified data, F3 coverage and fixed split

- **quote_time_log Dec-2026:** 588 files, 3,363,718 rows, 76,133 unique tickers, 27 ET dates (2026-12-03..2026-12-29, America/New_York from `game_start_utc`); sports {'NBA': {'rows': 1554298, 'tickers': 37957, 'joined': 16567}, 'NHL': {'rows': 380860, 'tickers': 9158, 'joined': 2579}, 'NFL': {'rows': 157458, 'tickers': 2282, 'joined': 0}, 'NCAAB': {'rows': 1271102, 'tickers': 26736, 'joined': 14590}}.
- **results.jsonl:** 34,399 rows, 33,925 yes/no tickers; joined quote-log tickers=33,736 by sport {'NBA': 16567, 'NHL': 2579, 'NFL': 0, 'NCAAB': 14590}; full 15+ date / 23k+ leg F3 coverage PASS=True. INCONCLUSIVE for Dec-2026 game lines: results.jsonl has 0 KXNBAGAME/KXNHLGAME/KXNFLGAME tickers; outcomes from games tables. NBA/NHL prop tickers join results.jsonl; NCAAB game lines also join; full 15+ ET date/23k+ leg coverage audited globally.
- **Panel:** 49,397 NBA/NHL/NFL tickers with first(earliest logged pregame) and close(latest pregame) snapshot; 32,744 settled-outcome tickers on 24 ET dates (2026-12-03..2026-12-27); by sport {'NBA': 36687, 'NHL': 8532, 'NFL': 2234}; by market group {'prop_threes': 7569, 'prop_rebounds': 7389, 'prop_points': 6766, 'spread': 6549, 'total': 6418, 'prop_points_nhl': 6267, 'prop_assists': 5809, 'moneyline': 686}; settled-outcome split: train Dec-03..Dec-10 (8 ET dates, 9,640 tickers), test Dec-11..Dec-27 (16 ET dates, 22,691 tickers), zero game overlap; Nov 28-29 rows=0.
- **Outcome audit:** game outcomes from nba/nhl/nfl games tables (13,604/14,431 game tickers, ET date mismatches vs games date column=0); props from results.jsonl (19,140/34,966 tickers, box-match share=0.832, DNP excluded=277, results-vs-box inconsistent excluded=6).
- **First-snapshot lead time (median hours to tip):** moneyline=31.86h (p10=19.8, p90=33.9), prop_assists=10.38h (p10=4.4, p90=24.9), prop_points=10.38h (p10=4.4, p90=25.3), prop_points_nhl=7.88h (p10=3.8, p90=10.8), prop_rebounds=10.38h (p10=4.4, p90=25.3), prop_threes=10.88h (p10=4.4, p90=25.3), spread=25.31h (p10=18.8, p90=32.9), total=25.82h (p10=18.8, p90=33.0); median snapshots per ticker=19, single-snapshot tickers=890; first-snapshot ET hour counts={'00': 3466, '01': 417, '11': 21590, '12': 366, '13': 557, '14': 3661, '15': 877, '16': 603, '17': 1479, '18': 3030, '19': 1946, '20': 2283, '21': 2440, '22': 1756, '23': 2982}.
- **B1_market_close:** real-vig consensus close from `book_game_snapshots_dec` (28+ books, h<=0.5h) for moneyline/spread/total and `sharp_event_odds` close (9-10 books) for props; test outcome coverage 2039/22691 (AVAILABLE_PARTIAL); by market group {'moneyline': {'n': 750, 'b1_matched': 598}, 'prop_assists': {'n': 5978, 'b1_matched': 834}, 'prop_points': {'n': 6967, 'b1_matched': 1171}, 'prop_points_nhl': {'n': 6623, 'b1_matched': 904}, 'prop_rebounds': {'n': 7616, 'b1_matched': 1153}, 'prop_threes': {'n': 7782, 'b1_matched': 1127}, 'spread': {'n': 6879, 'b1_matched': 442}, 'total': {'n': 6802, 'b1_matched': 441}}.

## 2. First-snapshot vs close calibration (test split, real Kalshi asks)

| cell | n | hit | mean first ask | mean fee | hit-ask | fee ROI | Brier first mid | Brier close mid | drift c |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA / moneyline | 198 | 0.5000 | 0.5092 | 0.0195 | -0.0092 | -0.0544 | 0.22412 | 0.22189 | -0.20 |
| NBA / spread | 1,625 | 0.2812 | 0.3004 | 0.0163 | -0.0192 | -0.1121 | 0.16008 | 0.15694 | -0.93 |
| NBA / total | 1,453 | 0.4900 | 0.5107 | 0.0164 | -0.0207 | -0.0703 | 0.17411 | 0.17745 | +0.20 |
| NBA / prop | 9,026 | 0.3858 | 0.4007 | 0.0146 | -0.0150 | -0.0712 | 0.13696 | 0.13393 | +0.17 |
| NHL / moneyline | 164 | 0.5000 | 0.5080 | 0.0200 | -0.0080 | -0.0530 | 0.24739 | 0.24908 | -0.07 |
| NHL / spread | 274 | 0.2445 | 0.2708 | 0.0178 | -0.0263 | -0.1528 | 0.17060 | 0.16978 | +0.21 |
| NHL / total | 760 | 0.5303 | 0.5956 | 0.0154 | -0.0653 | -0.1321 | 0.15265 | 0.15306 | +0.55 |
| NHL / prop | 1,110 | 0.1694 | 0.2061 | 0.0152 | -0.0367 | -0.2349 | 0.12520 | 0.12264 | +0.08 |
| NFL / moneyline | 66 | 0.3636 | 0.5050 | 0.0188 | -0.1414 | -0.3058 | 0.21109 | 0.20916 | +0.00 |
| NFL / spread | 841 | 0.1926 | 0.2881 | 0.0163 | -0.0955 | -0.3672 | 0.13530 | 0.13510 | +0.07 |
| NFL / total | 627 | 0.4099 | 0.5126 | 0.0164 | -0.1027 | -0.2251 | 0.20811 | 0.20629 | +0.02 |
| ALL / ALL | 16,144 | 0.3675 | 0.3955 | 0.0154 | -0.0279 | -0.1054 | 0.14955 | 0.14776 | +0.01 |

- **Close better than first-snapshot mid (test, paired cluster bootstrap):** Brier gain +0.001790 game CI [+0.0006,+0.0030], date CI [-0.0001,+0.0038]; logloss gain +0.003292 game CI [-0.0002,+0.0068], date CI [-0.0038,+0.0095].
- **Drift predicts outcome?** Regression `(y - first_mid) ~ drift_mid`: pooled slope +0.894 (game t=+7.64, date t=+4.80); by sport: NBA: beta=+0.872 (date t=+4.71); NHL: beta=+1.150 (date t=+5.51); NFL: beta=+1.995 (date t=+0.99)

## 3. Fee-adjusted taker ROI at first ask by price band + price-matched placebo (test split)

| cell | n | ET dates | hit | mean price | fee | ROI | game CI | date CI | q_BH | q_Holm | placebo ROI | delta p |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| U_YES_ALL_<5c | 538 | 15 | 0.0335 | 0.0429 | 0.0100 | -0.3673 | [-0.6480,-0.0249] | [-0.7179,-0.0523] | 1.0000 | 1.0000 | +0.7903 | 1.0000 |
| U_YES_ALL_5-10c | 2,031 | 15 | 0.0615 | 0.0816 | 0.0100 | -0.3281 | [-0.4536,-0.1942] | [-0.4774,-0.1643] | 1.0000 | 1.0000 | +0.0686 | 1.0000 |
| U_YES_ALL_10-20c | 3,518 | 15 | 0.1313 | 0.1518 | 0.0125 | -0.2011 | [-0.2706,-0.1265] | [-0.2994,-0.1052] | 1.0000 | 1.0000 | -0.0996 | 0.9930 |
| U_YES_ALL_20-35c | 3,328 | 16 | 0.2383 | 0.2709 | 0.0200 | -0.1810 | [-0.2413,-0.1221] | [-0.2464,-0.0956] | 1.0000 | 1.0000 | -0.0854 | 1.0000 |
| U_YES_ALL_35-50c | 1,435 | 16 | 0.3791 | 0.4232 | 0.0200 | -0.1446 | [-0.2276,-0.0670] | [-0.2912,-0.0289] | 1.0000 | 1.0000 | +0.0498 | 1.0000 |
| U_YES_ALL_>50c | 5,294 | 16 | 0.7539 | 0.7843 | 0.0157 | -0.0577 | [-0.0829,-0.0349] | [-0.1177,-0.0113] | 1.0000 | 1.0000 | -0.0067 | 1.0000 |
| U_YES_NBA_<5c | 487 | 13 | 0.0370 | 0.0430 | 0.0100 | -0.3023 | [-0.5922,+0.0797] | [-0.6643,+0.0593] | 1.0000 | 1.0000 | -0.4830 | 0.1179 |
| U_YES_NBA_5-10c | 1,610 | 14 | 0.0634 | 0.0809 | 0.0100 | -0.3034 | [-0.4433,-0.1510] | [-0.4799,-0.1196] | 1.0000 | 1.0000 | -0.2310 | 0.8452 |
| U_YES_NBA_10-20c | 2,655 | 14 | 0.1390 | 0.1510 | 0.0124 | -0.1495 | [-0.2303,-0.0611] | [-0.2086,-0.0935] | 1.0000 | 1.0000 | -0.1730 | 0.2837 |
| U_YES_NBA_20-35c | 2,388 | 14 | 0.2466 | 0.2707 | 0.0200 | -0.1514 | [-0.2263,-0.0877] | [-0.2216,-0.0477] | 1.0000 | 1.0000 | -0.1148 | 0.8951 |
| U_YES_NBA_35-50c | 909 | 14 | 0.4015 | 0.4230 | 0.0200 | -0.0935 | [-0.1950,+0.0145] | [-0.1583,-0.0282] | 1.0000 | 1.0000 | +0.0048 | 0.9980 |
| U_YES_NBA_>50c | 4,253 | 14 | 0.7776 | 0.7913 | 0.0156 | -0.0363 | [-0.0599,-0.0134] | [-0.0596,-0.0158] | 1.0000 | 1.0000 | -0.0208 | 0.9241 |
| U_YES_NHL_5-10c | 261 | 12 | 0.0575 | 0.0854 | 0.0100 | -0.3973 | [-0.7158,-0.0202] | [-0.7463,+0.0106] | 1.0000 | 1.0000 | +0.3994 | 0.9990 |
| U_YES_NHL_10-20c | 588 | 12 | 0.1139 | 0.1553 | 0.0131 | -0.3233 | [-0.4782,-0.1444] | [-0.5064,-0.0312] | 1.0000 | 1.0000 | +0.2455 | 1.0000 |
| U_YES_NHL_20-35c | 652 | 13 | 0.2347 | 0.2721 | 0.0200 | -0.1967 | [-0.3189,-0.0694] | [-0.3026,-0.1073] | 1.0000 | 1.0000 | -0.0351 | 1.0000 |
| U_YES_NHL_35-50c | 240 | 13 | 0.3958 | 0.4264 | 0.0200 | -0.1132 | [-0.2563,+0.0252] | [-0.2013,+0.0176] | 1.0000 | 1.0000 | +0.0303 | 0.9860 |
| U_YES_NHL_>50c | 562 | 13 | 0.7295 | 0.7925 | 0.0152 | -0.0968 | [-0.1689,-0.0254] | [-0.2606,+0.0146] | 1.0000 | 1.0000 | -0.0006 | 1.0000 |
| U_YES_NFL_<5c | 46 | 9 | 0.0000 | 0.0411 | 0.0100 | -1.0000 | [-1.0000,-1.0000] | [-1.0000,-1.0000] | 1.0000 | 1.0000 | +3.7786 | 1.0000 |
| U_YES_NFL_5-10c | 160 | 9 | 0.0500 | 0.0821 | 0.0100 | -0.4573 | [-0.8576,+0.0550] | [-1.0000,+0.0711] | 1.0000 | 1.0000 | +1.9861 | 1.0000 |
| U_YES_NFL_10-20c | 275 | 9 | 0.0945 | 0.1527 | 0.0125 | -0.4277 | [-0.7178,-0.0934] | [-0.9251,+0.0382] | 1.0000 | 1.0000 | +0.9172 | 1.0000 |
| U_YES_NFL_20-35c | 288 | 9 | 0.1771 | 0.2705 | 0.0200 | -0.3905 | [-0.6532,-0.1458] | [-0.9439,+0.1074] | 1.0000 | 1.0000 | +0.3134 | 1.0000 |
| U_YES_NFL_35-50c | 286 | 9 | 0.2937 | 0.4212 | 0.0200 | -0.3342 | [-0.5209,-0.1245] | [-0.8557,+0.0837] | 1.0000 | 1.0000 | +0.1659 | 1.0000 |
| U_YES_NFL_>50c | 479 | 9 | 0.5720 | 0.7133 | 0.0172 | -0.2169 | [-0.3591,-0.0660] | [-0.6863,+0.1140] | 1.0000 | 1.0000 | +0.0949 | 1.0000 |
| U_NO_ALL_<5c | 228 | 15 | 0.1009 | 0.0409 | 0.0100 | +0.9828 | [+0.1664,+1.9438] | [-1.0000,+4.2468] | 1.0000 | 1.0000 | -0.3879 | 0.2827 |
| U_NO_ALL_5-10c | 645 | 15 | 0.0915 | 0.0819 | 0.0100 | -0.0044 | [-0.2526,+0.2851] | [-0.2829,+0.3298] | 1.0000 | 1.0000 | -0.3282 | 0.0100 |
| U_NO_ALL_10-20c | 1,583 | 16 | 0.1522 | 0.1544 | 0.0130 | -0.0904 | [-0.2111,+0.0458] | [-0.3221,+0.2108] | 1.0000 | 1.0000 | -0.2066 | 0.1978 |
| U_NO_ALL_20-35c | 1,814 | 16 | 0.2663 | 0.2700 | 0.0200 | -0.0818 | [-0.1648,+0.0007] | [-0.1736,+0.0109] | 1.0000 | 1.0000 | -0.1756 | 0.0280 |
| U_NO_ALL_35-50c | 971 | 16 | 0.4779 | 0.4353 | 0.0200 | +0.0495 | [-0.0542,+0.1631] | [-0.1372,+0.2817] | 1.0000 | 1.0000 | -0.1474 | 0.0190 |
| U_NO_ALL_>50c | 10,899 | 16 | 0.8200 | 0.8141 | 0.0146 | -0.0105 | [-0.0246,+0.0029] | [-0.0320,+0.0121] | 1.0000 | 1.0000 | -0.0561 | 0.0010 |
| U_NO_NBA_<5c | 58 | 12 | 0.0172 | 0.0469 | 0.0100 | -0.6970 | [-1.0000,-0.0191] | [-1.0000,+0.0823] | 1.0000 | 1.0000 | -0.3173 | 0.8671 |
| U_NO_NBA_5-10c | 567 | 14 | 0.0758 | 0.0831 | 0.0100 | -0.1858 | [-0.4156,+0.0852] | [-0.4019,+0.0997] | 1.0000 | 1.0000 | -0.2950 | 0.2238 |
| U_NO_NBA_10-20c | 1,409 | 14 | 0.1398 | 0.1541 | 0.0130 | -0.1633 | [-0.2741,-0.0400] | [-0.2955,+0.0352] | 1.0000 | 1.0000 | -0.1661 | 0.4745 |
| U_NO_NBA_20-35c | 1,595 | 14 | 0.2583 | 0.2696 | 0.0200 | -0.1080 | [-0.1915,-0.0113] | [-0.1867,-0.0126] | 1.0000 | 1.0000 | -0.1373 | 0.2398 |
| U_NO_NBA_35-50c | 579 | 14 | 0.4577 | 0.4344 | 0.0200 | +0.0073 | [-0.1367,+0.1488] | [-0.1552,+0.1511] | 1.0000 | 1.0000 | -0.1058 | 0.0949 |
| U_NO_NBA_>50c | 8,090 | 14 | 0.8195 | 0.8230 | 0.0143 | -0.0212 | [-0.0364,-0.0047] | [-0.0387,-0.0081] | 1.0000 | 1.0000 | -0.0347 | 0.1279 |
| U_NO_NHL_<5c | 139 | 13 | 0.0935 | 0.0377 | 0.0100 | +0.9608 | [-0.1099,+2.2062] | [-1.0000,+4.5081] | 1.0000 | 1.0000 | -0.8556 | 0.0010 |
| U_NO_NHL_5-10c | 32 | 9 | 0.1875 | 0.0638 | 0.0100 | +1.5424 | [-0.1598,+3.5648] | [-1.0000,+5.7575] | 1.0000 | 1.0000 | -0.5743 | 0.1389 |
| U_NO_NHL_10-20c | 104 | 13 | 0.2019 | 0.1563 | 0.0128 | +0.1939 | [-0.3590,+0.7900] | [-0.5602,+1.2321] | 1.0000 | 1.0000 | -0.2838 | 0.1489 |
| U_NO_NHL_20-35c | 109 | 13 | 0.2569 | 0.2625 | 0.0200 | -0.0906 | [-0.3731,+0.2060] | [-0.4208,+0.2543] | 1.0000 | 1.0000 | -0.2137 | 0.2448 |
| U_NO_NHL_35-50c | 170 | 13 | 0.4647 | 0.4385 | 0.0200 | +0.0135 | [-0.1579,+0.1810] | [-0.1168,+0.1863] | 1.0000 | 1.0000 | -0.1007 | 0.0969 |

- Total ROI cells computed: 96 (first 40 with n>=20 shown; full table in JSON); cells with ROI>0 and both clustered CI lower>0, n>=50, >=15 ET dates, BH/Holm<=0.05: [].
- Most sport x price-band first-ask cells have negative exact-taker ROI. A few low-price NO-side cells (e.g. U_NO_ALL_<5c ROI +98%, n=228) are positive but fail the >=15 ET-date gate and/or have a date-cluster CI crossing zero; none survives BH/Holm.
- Unconditional first-ask YES/NO cells compare against an opposite-side price-matched placebo; model-selected cells compare against non-selected same-side price-matched rows; all reported cells are exact taker fee adjusted with spread<=0.05 and DNP excluded.

## 4. Walk-forward OOS models vs baselines (Brier / log-loss)

- Model split: train 2026-12-03..2026-12-10 (5,156 rows), test 2026-12-11..2026-12-27 (16,144 rows); game overlap=0, ticker overlap=0.

| model | baseline | n | Brier model | Brier base | logloss model | logloss base |
|---|---|---:|---:|---:|---:|---:|
| RESID_FIRST | kalshi_first_mid | 16,144 | 0.14688 | 0.14609 | 0.46048 | 0.45754 |
| RESID_FULL | kalshi_first_mid | 16,144 | 0.14785 | 0.14609 | 0.46335 | 0.45754 |
| RESID_FIRST | kalshi_close_mid | 16,144 | 0.14688 | 0.14531 | 0.46048 | 0.45579 |
| RESID_FULL | kalshi_close_mid | 16,144 | 0.14785 | 0.14531 | 0.46335 | 0.45579 |
| RESID_FIRST | B1_market_close | 1,696 | 0.23044 | 0.22667 | 0.65319 | 0.64487 |
| RESID_FULL | B1_market_close | 1,696 | 0.23071 | 0.22667 | 0.65389 | 0.64487 |

- Model beats both B1_market_close and Kalshi mid with both cluster CIs: {'RESID_FIRST': False, 'RESID_FULL': False}.

## 5. Feature discovery sweeps (7 new candidates, strict WF OOS + BH/Holm)

| candidate | metric | cluster | delta gain (candidate - base) | CI95 | p | q_BH | q_Holm |
|---|---|---|---:|---|---:|---:|---:|
| new_lead_hours | brier | gid | -0.000115 | [-0.000224,-0.000012] | 0.9840 | 1.0000 | 1.0000 |
| new_lead_hours | brier | date | -0.000115 | [-0.000170,-0.000047] | 1.0000 | 1.0000 | 1.0000 |
| new_lead_hours | logloss | gid | -0.000414 | [-0.000711,-0.000119] | 0.9980 | 1.0000 | 1.0000 |
| new_lead_hours | logloss | date | -0.000414 | [-0.000635,-0.000152] | 1.0000 | 1.0000 | 1.0000 |
| new_rest_diff | brier | gid | +0.000001 | [-0.000001,+0.000003] | 0.2238 | 0.9336 | 1.0000 |
| new_rest_diff | brier | date | +0.000001 | [-0.000001,+0.000003] | 0.2318 | 0.9336 | 1.0000 |
| new_rest_diff | logloss | gid | +0.000002 | [-0.000004,+0.000009] | 0.2647 | 0.9336 | 1.0000 |
| new_rest_diff | logloss | date | +0.000002 | [-0.000004,+0.000008] | 0.2667 | 0.9336 | 1.0000 |
| new_b2b_any | brier | gid | +0.000116 | [-0.000218,+0.000475] | 0.2418 | 0.9336 | 1.0000 |
| new_b2b_any | brier | date | +0.000116 | [-0.000183,+0.000459] | 0.2438 | 0.9336 | 1.0000 |
| new_b2b_any | logloss | gid | +0.000371 | [-0.000515,+0.001321] | 0.2008 | 0.9336 | 1.0000 |
| new_b2b_any | logloss | date | +0.000371 | [-0.000334,+0.001170] | 0.1708 | 0.9336 | 1.0000 |
| new_form5_diff | brier | gid | -0.000166 | [-0.000482,+0.000161] | 0.8282 | 1.0000 | 1.0000 |
| new_form5_diff | brier | date | -0.000166 | [-0.000586,+0.000240] | 0.7732 | 1.0000 | 1.0000 |
| new_form5_diff | logloss | gid | -0.000550 | [-0.001398,+0.000334] | 0.8881 | 1.0000 | 1.0000 |
| new_form5_diff | logloss | date | -0.000550 | [-0.001737,+0.000495] | 0.8292 | 1.0000 | 1.0000 |
| new_prev_total5 | brier | gid | -0.000083 | [-0.000207,+0.000051] | 0.8971 | 1.0000 | 1.0000 |
| new_prev_total5 | brier | date | -0.000083 | [-0.000210,-0.000000] | 0.9750 | 1.0000 | 1.0000 |
| new_prev_total5 | logloss | gid | -0.000141 | [-0.000502,+0.000262] | 0.7403 | 1.0000 | 1.0000 |
| new_prev_total5 | logloss | date | -0.000141 | [-0.000307,+0.000001] | 0.9730 | 1.0000 | 1.0000 |
| new_vol_oi_ratio | brier | gid | -0.000015 | [-0.000026,-0.000005] | 0.9950 | 1.0000 | 1.0000 |
| new_vol_oi_ratio | brier | date | -0.000015 | [-0.000030,-0.000001] | 0.9790 | 1.0000 | 1.0000 |
| new_vol_oi_ratio | logloss | gid | -0.000047 | [-0.000080,-0.000019] | 0.9990 | 1.0000 | 1.0000 |
| new_vol_oi_ratio | logloss | date | -0.000047 | [-0.000086,-0.000008] | 0.9920 | 1.0000 | 1.0000 |
| new_main_rank | brier | gid | -0.000669 | [-0.001095,-0.000292] | 1.0000 | 1.0000 | 1.0000 |
| new_main_rank | brier | date | -0.000669 | [-0.001151,-0.000165] | 0.9920 | 1.0000 | 1.0000 |
| new_main_rank | logloss | gid | -0.002174 | [-0.003851,-0.000677] | 0.9960 | 1.0000 | 1.0000 |
| new_main_rank | logloss | date | -0.002174 | [-0.003855,-0.000266] | 0.9810 | 1.0000 | 1.0000 |

Candidates: `new_lead_hours` (log hours from first snapshot to tip), `new_rest_diff` (home-away rest, schedule/fatigue), `new_b2b_any` (either team back-to-back), `new_form5_diff` (5-game margin form, hidden luck), `new_prev_total5` (prior 5-game combined scoring pace), `new_vol_oi_ratio` (first-snapshot volume/OpenInterest), `new_main_rank` (rung distance from main line). All causal at first snapshot time.

## 6. Historical analog: odds_hist.db open vs close (read-only)

- **Audit:** {'tables': ['events', 'prop_lines', 'ledger', 'runs'], 'events_by_sport': {'americanfootball_nfl': 1010, 'basketball_nba': 3632, 'icehockey_nhl': 2633}, 'prop_lines_by_sport_market': {'americanfootball_nfl|player_reception_yds': 63984, 'americanfootball_nfl|player_receptions': 57351, 'americanfootball_nfl|player_rush_yds': 23357, 'basketball_nba|player_assists': 91091, 'basketball_nba|player_points': 147187, 'basketball_nba|player_rebounds': 124261, 'basketball_nba|player_threes': 117853, 'icehockey_nhl|player_points': 23032, 'icehockey_nhl|player_shots_on_goal': 41796}, 'game_line_rows': 0}; INCONCLUSIVE: odds_hist.db prop_lines has 0 game-line markets (player props only); historical game moneyline/spread/total analog unavailable; INCONCLUSIVE: no local NFL player-game outcome table for odds_hist join.
- **Same-line open (h>=6h) vs close (h<=0.5h) pairs:** 4,712 ({'NBA': 3005, 'NHL': 1707}), outcome-matched=2,655 ({'NBA': 2655}, seasons {'2024-25': 871, '2025-26': 1784}). Outcomes: NBA `fbq795_work/box_compact.parquet`; NHL `nhl_box_history.parquet` pid-name map produced 0 matched outcomes (NHL historical INCONCLUSIVE); no 2023-24 early snapshots; NFL has no local player-outcome table (INCONCLUSIVE).

| season | sport | n | dates | Brier open | Brier close | LL open | LL close | mean |drift| c |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 2024-25 | NBA | 871 | 37 | 0.24393 | 0.24360 | 0.68074 | 0.68019 | 2.00 |
| 2024-25 | ALL | 871 | 37 | 0.24393 | 0.24360 | 0.68074 | 0.68019 | 2.00 |
| 2025-26 | NBA | 1,784 | 61 | 0.24030 | 0.23664 | 0.67337 | 0.66587 | 2.37 |
| 2025-26 | ALL | 1,784 | 61 | 0.24030 | 0.23664 | 0.67337 | 0.66587 | 2.37 |

- Historical drift-outcome regression `(y - p_open) ~ drift` on OOS seasons: 2024-25 NBA n=871: beta=+0.72 (t=+1.06); 2024-25 ALL n=871: beta=+0.72 (t=+1.06); 2025-26 NBA n=1784: beta=+1.93 (t=+5.68); 2025-26 ALL n=1784: beta=+1.93 (t=+5.68)
- **WF coverage caveat:** odds_hist early (h>=6h) snapshots exist only from 2024-25 onward (0 same-line pairs in 2023-24), so the historical WF cannot train on 2023-24 and is a limited 2024-25/2025-26 analog (NBA only for outcomes).
- 2025-26 NBA close-vs-open calibration: Brier gain +0.00366, logloss gain +0.00750 (BH q=0.013, Holm 0.28 -> fails Holm); open-vs-close drift predicts outcome ex post but drift is observed only after open entry, so it is not a tradable open rule.
- Historical open real-vig ROI cells computed: 24 (0 positive); best H_2024-25_NBA_under_20-35c ROI -0.0195 (n=15); none passes the gate; see JSON for per-cell ROI and clustered CIs.

## 7. Multiplicity and verdict

- Formal tests=290, BH q<=0.05=24, Holm<=0.05=10, min q_BH=1.7579271371914729e-10, min q_Holm=2.9e-10; feature-sweep family tests=28, BH<=0.05=0, Holm<=0.05=0, min q_BH=0.9335664335664337.
- ROI pass cells: []; model beats both B1 and mid: False; calibration/process win: False; dual baseline satisfied: False (B1 close coverage is partial); F3 full coverage: True (Dec game-line results join INCONCLUSIVE).
- The BH-significant formal tests are ex-post drift-to-outcome slopes and historical close-vs-open calibration/placebo-delta comparisons, not positive fee-adjusted ROI rules. Close-vs-first Brier gain is BH-significant on game clusters (q=0.024) but not on ET-date clusters or Holm (q_Holm=0.536), so it does not clear the DEPLOYABLE FIX process-win bar; the only 10 Holm-significant tests are ex-post drift-outcome slopes (not tradable at entry).
- **Why it missed:** early first-snapshot asks on the tradeable panel are already close to the closing mid; the residual drift is mostly unpredictable news/time, spreads are wider early, and the exact taker fee plus early spread gap exceed the exploitable signal in every sport x price-band cell. No pre-snapshot feature adds OOS Brier/log-loss, and no model beats both B1_market_close and Kalshi mid.
- **Next branch 1:** capture true listing-time snapshots (not left-censored at data start) and test opening-limit/maker fills with the fill-conditional maker simulator on `fbq404_work/shadow_sim.parquet` (separate study; no maker claim here).
- **Next branch 2:** extend the Dec-2026 window past 15+ settled ET dates including Dec-27+ game outcomes and join real-vig B1 close for all prop rungs; test lineup/injury news release microstructure (pre- vs post-announcement) instead of first-snapshot timing.

## 8. Artifacts and hygiene

- Script: `research/freebuff_runs/fbq902_env_early_listing_first_hour_vs_close.py`; metrics: `research/freebuff_runs/fbq902_env_early_listing_first_hour_vs_close.json`; report: `research/freebuff_runs/fbq902_env_early_listing_first_hour_vs_close.md`; OOS preds CSV kept=False (kept only if EDGE or DEPLOYABLE FIX).
- Work intermediates removed after completion; no shared input parquets deleted; no tracked report overwritten; MASTER_FINDINGS.md appended only; no git commit/push.
