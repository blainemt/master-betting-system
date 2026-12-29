# FBQ-833: MLB 2027 Right-tail Ceiling YES T9: Pitcher Strikeout Ceilings (CSW%, Stuff+ proxy, Opponent Whiff, Umpire Zone) and Batter Total-Bases/HR Ceilings (Barrel Rate, Fly-ball Pitcher, Park, Temperature, Wind) with a Data Gate

Research only. Zero live wiring. Read-only derived parquets / JSON / CSV and read-only SQLite audit (`?mode=ro`); no bets/orders/API calls; no secrets; no git commit/push; local Python + NumPy/SciPy/DuckDB compute.

Generated: 2026-12-27T04:01:22.090409+00:00

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

- **Gates:** K 2026 KXMLBKS real panel ET dates=184 (>=15 gate=True); B1_market_close F1/F2 available=False; batter prop market available=False; Dec-2026 quote_time_log MLB records=False (Dec-2026 secondary forward check=INCONCLUSIVE); batter 2026 F3=INCONCLUSIVE; 2027 season started=False.
- **Gate results:** K F3 beats Kalshi mid on Brier+LogLoss=False (by variant {'K_CEILING': False, 'K_INTERACT': False}); K F3 fee-adjusted ROI passing cells=[]; K outcome right-tail beats prior={'F1': False, 'F2': True, 'F3': True}; batter right-tail beats prior={'F1_tb': False, 'F1_hr': False, 'F2_tb': True, 'F2_hr': True}.
- **Multiplicity (formal battery):** formal tests=74; BH q<=0.05=24; Holm<=0.05=24; BH-significant gain cells=24. Sweep family: tests=44, BH<=0.05=44, Holm<=0.05=44.

## 0. Strongest counterargument first

- Local MLB inventory is minimal: `research/mlb_specialist/data/` subfolders are empty, `samples/sc.csv` is one day (2025-07-04, 15 games, 4,424 pitches), `samples/pf.csv` is an HTML page, and there are no MLB rows in `fs_parlay_legs.parquet`, `data/odds_hist.db`, `odds_api_historical`, Dec-2026 `quote_time_log`, `results.jsonl`, or `shadow_sim.parquet`. There are no local real-vig MLB player-prop book prices for 2024/2025 (B1_market_close F1/F2 absent) and no local batter TB/HR prop market prices in any season. 2026 batter-game outcomes are absent (`sc_batter_game` stops at 2025).
- Only the 2026 KXMLBKS strikeout ladder (derived by FBQ-529 from Kalshi candlesticks) supplies a real MLB player-prop market panel; it is single-season (2026), so the F1/F2 real-vig book-ladder baseline cannot be built and the dual-baseline EDGE gate cannot be met. The MLB specialist backtests already found the market beat the K and outs models on Brier vs Kalshi mid. High strikeout alt rungs also carry thin liquidity, wide relative spread, and the exact taker fee. 2027 Opening Day (Mar 24 2027) is in the future, so the 2027 ceiling fold is forward-shadow only.

## 1. Data inventory audit (exact)

- `research/mlb_specialist/data/` subfolders: {"_work": 0, "box_bat": 0, "box_pit": 0, "features": 0, "games": 0, "kalshi": 0, "lines": 0, "parks": 0, "ref": 0, "sc_agg": 0, "weather": 0} files.
- `research/mlb_specialist/samples/`: {"box.json": {"bytes": 172420}, "cb.json": {"bytes": 3750}, "glidx.html": {"bytes": 19663}, "om.json": {"bytes": 1642}, "pf.csv": {"bytes": 120749, "is_html": true}, "sc.csv": {"bytes": 3033934, "rows": 4424, "cols": ["game_date", "game_pk"], "date_min": "2025-07-04", "date_max": "2025-07-04", "games": 15}, "sched.json": {"bytes": 108204, "totalGames": 15, "dates": ["2025-07-04"]}}
- FBQ-529 derived work inputs (`fbq529_work/`): games_2023..2026 rows={"games_2023.parquet": 2430, "games_2024.parquet": 2430, "games_2025.parquet": 2430, "games_2026.parquet": 2430}; box_starters rows={"box_starters_2023.parquet": 4782, "box_starters_2024.parquet": 4790, "box_starters_2025.parquet": 4800, "box_starters_2026.parquet": 4802}; kalshi_k_quotes rows=31815.
- FBQ-529 Statcast pitch aggregates (`fbq529_work/sc_agg/`): {"bg_2023.parquet": [69456, "2023-03-30", "2023-10-01"], "bg_2024.parquet": [70154, "2024-03-20", "2024-09-30"], "bg_2025.parquet": [70565, "2025-03-18", "2025-09-28"], "bg_2026.parquet": [72967, "2026-03-25", "2026-09-27"], "pg_2023.parquet": [20629, "2023-03-30", "2023-10-01"], "pg_2024.parquet": [20693, "2024-03-20", "2024-09-30"], "pg_2025.parquet": [20868, "2025-03-18", "2025-09-28"], "pg_2026.parquet": [20800, "2026-03-25", "2026-09-27"], "ug_2023.parquet": [2430, "2023-03-30", "2023-10-01"], "ug_2024.parquet": [2429, "2024-03-20", "2024-09-30"], "ug_2025.parquet": [2430, "2025-03-18", "2025-09-28"], "ug_2026.parquet": [2429, "2026-03-25", "2026-09-27"]}
- FBQ-530 derived work inputs (`fbq530_work/`): games_panel rows=7289 seasons=None; sbr_venues_runs rows=11040; sc_batter_game rows={"sc_batter_game_2023.parquet": 48769, "sc_batter_game_2024.parquet": 48797, "sc_batter_game_2025.parquet": 37034}; sc_pitcher_game rows={"sc_pitcher_game_2023.parquet": 20629, "sc_pitcher_game_2024.parquet": 20693, "sc_pitcher_game_2025.parquet": 15794}.
- `fs_parlay_legs.parquet`: rows=949971, sports={"NBA": 779307, "NFL": 82076, "NCAAB": 68286, "NHL": 20302}, MLB rows=0, translated_main_fair rows=631421.
- `data/odds_hist.db` (read-only `?mode=ro` audit): events=7275 by_sport={"americanfootball_nfl": 1010, "basketball_nba": 3632, "icehockey_nhl": 2633} MLB=0; prop_lines=689912 by_sport={"americanfootball_nfl": 144692, "basketball_nba": 480392, "icehockey_nhl": 64828} MLB=0.
- `data/odds_api_historical/event_odds/` sport dirs={"sport_dirs": ["sport=nba", "sport=ncaab", "sport=ncaaf", "sport=nfl", "sport=nhl"], "has_mlb": false}; shadow_sim rows=9989 sports={"NBA": 5536, "NCAAB": 3889, "NHL": 564} MLB rows=0; maker_fill_simulator present=True.
- Dec-2026 coverage audit: quote_time_log {"n_files": 541, "rows": 3116912, "unique_legs": 69540, "et_dates": 25, "min_et": "2026-12-03 18:00:00", "max_et": "2026-12-27 21:00:00", "mlb_rows": 0, "top_series": {"KXNCAAMBTOTAL": 606782, "KXNCAAMBSPREAD": 490432, "KXNBA3PT": 270156, "KXNBAREB": 261352, "KXNBAPTS": 239392, "KXNBASPREAD": 229152, "KXNBAAST": 204466, "KXNBATOTAL": 201492, "KXNHLPTS": 179060, "KXNCAAMBGAME": 103896, "KXNHLTOTAL": 99396, "KXNFLSPREAD": 79600, "KXNFLTOTAL": 58976, "KXNHLSPREAD": 44176, "KXNHLGAME": 22088, "KXNBAGAME": 20288, "KXNFLGAME": 6208}}; results.jsonl={"rows": 31540, "unique_tickers": 31540, "mlb_rows": 0}; full F3 global coverage gate=True; MLB Dec-2026 present=False.
- Local 2026 KXMLBKS derived panel: {"rows": 31815, "games": 2395, "tickers": 31815, "open_min": "2026-03-24T00:45:00Z", "open_max": "2026-09-27T17:15:00Z", "close_min": "2026-03-26T04:09:57Z", "close_max": "2026-09-27T22:10:32Z", "floor_strike_min": 0.5, "floor_strike_max": 13.5, "results": {"no": 17573, "yes": 14242}, "source_note": "Derived by FBQ-529 fetch_candles4.py from Kalshi KXMLBKS candlesticks (research/freebuff_runs/fbq529_work/kalshi_k_quotes.parquet)."}.

## 2. Ingest specification and forward-shadow plan

- **Required data for full MLB 2027 ceiling study (not present locally):** (a) multi-season Statcast pitch-level data 2022-2027: called-strike + whiff (CSW%), velo/spin/movement (Stuff+ proxy), zone/called-strike by umpire (HP ump id), batter barrel/hard-hit/launch angle/bb_type (fly-ball pitcher), batter game TB/HR/PA; (b) probable/actual starters and lineups with timestamps; (c) park factors (multi-season venue runs/HR); (d) game weather temperature and wind direction/speed; (e) real-vig sportsbook MLB player-prop odds with open/close timestamps for strikeouts, total bases and home runs (including alternate rungs); (f) pregame Kalshi MLB prop quotes (bid/ask, depth) joined to settled results.
- **Kalshi MLB series to capture forward from 2027 spring training:** `KXMLBKS` (pitcher strikeouts, all alt rungs), `KXMLBTB` (batter total bases), `KXMLBHR` (batter home runs), `KXMLBHIT` (batter hits), `KXMLBHRR` (hits+runs+RBI). Capture pregame bid/ask snapshots on a fixed horizon (e.g. 24h/6h/1h/10m) and at least one pre-tip quote per rung, with ET slate_date conversion and settled result mapping.
- **Forward-shadow plan:** starting 2027-03-24 Opening Day, record pregame Kalshi quotes for the five series above into the quote_time_log-style store, join to results.jsonl, require >=15 ET dates and >=23k legs for the F3 gate, run the frozen 2026-fit ceiling model (no refit) on 2027 games, and ingest real-vig book prop ladders (open/close) for B1_market_close. Until then, do not download from paid sources; no edge claim is made.

## 3. Fixed split, features and guardrails

- **Fixed split (MLB seasons):** F1 train 2023 -> test 2024; F2 train 2023+2024 -> test 2025; F3 train 2023+2024+2025 (frozen prior-season fit) -> test 2026 season (YTD prior to 2027 Opening Day); 2027 season has not started. Zero game_pk overlap between train and test; Nov 28-29 excluded; all features strictly prior-date causal. Dec-2026 real-ask legs are the zero-refit secondary forward check (MLB offseason: 0 MLB legs -> INCONCLUSIVE).
- **K ceiling model:** NB2 count regression (log link, offset log expected batters faced), analytic-gradient L-BFGS-B with L2; survival P(K>=rung) prices YES rungs; feature sets={"K_BASE": 24, "K_CEILING": 67, "K_INTERACT": 77}.
- **New candidate variables (strict WF, mechanism):** K: CSW% (called+whiff)/pitches, Stuff+ proxy (FB velo + whiff + CSW z-composite), opponent lineup whiff/K rate vs pitcher hand, umpire OZ called-strike zone expansion index; interactions c_csw_x_ump_zone, c_stuff_x_opp_whiff, c_csw_x_opp_whiff, c_velo_x_ump_zone, c_leash_x_ump_zone, c_krate_x_leash, c_whiff_x_opp_k, c_stuff_x_ump_zone, c_opp_whiff_x_ump_zone, c_rest_x_pitches. Batter: barrel/hard-hit/TB/HR prior rates, opposing-starter fly-ball/hard-contact proxy (barrel+HR allowed; no bb_type locally), park run factor, temp, wind-out; interactions c_barrel_x_flyball_pit, c_barrel_x_park_weather, c_hard_x_flyball_pit, c_barrel_x_windout, c_barrel_x_temp, c_tb_x_windout, c_hr_x_flyball_pit.
- **Guardrails:** translated_main_fair rows used=0 (MLB rows=0 in fs_parlay_legs); real Kalshi 2026 KXMLBKS mid/ask only for F3 K (spread<=0.05, exact ceil taker fee ceil(7*p*(1-p))/100, DNP excluded); ET slate_date joins; no maker claim (shadow_sim MLB rows=0); no paid-feed lookahead; read-only SQLite audit only (`?mode=ro`); no live/API/bets/secrets/git push.

## 4. Folds and model fits

- K F1: train=[2023] -> test=2024; n_train=4,782, n_test=4,789, test dates=2024-03-20..2024-09-29, ET dates=184, games=2,395, overlap=0, train_before_test=True; models={"K_BASE": {"alpha": 0.0238, "nll": 10693.5, "success": true}, "K_CEILING": {"alpha": 0.0116, "nll": 10548.82, "success": true}, "K_INTERACT": {"alpha": 0.0105, "nll": 10539.21, "success": true}}.
- K F2: train=[2023, 2024] -> test=2025; n_train=9,571, n_test=4,799, test dates=2025-03-18..2025-09-28, ET dates=184, games=2,400, overlap=0, train_before_test=True; models={"K_BASE": {"alpha": 0.0162, "nll": 21274.01, "success": true}, "K_CEILING": {"alpha": 0.0087, "nll": 21086.24, "success": true}, "K_INTERACT": {"alpha": 0.0083, "nll": 21074.56, "success": true}}.
- K F3: train=[2023, 2024, 2025] -> test=2026; n_train=14,370, n_test=4,801, test dates=2026-03-25..2026-09-27, ET dates=184, games=2,401, overlap=0, train_before_test=True; models={"K_BASE": {"alpha": 0.0148, "nll": 31870.44, "success": true}, "K_CEILING": {"alpha": 0.0098, "nll": 31679.74, "success": true}, "K_INTERACT": {"alpha": 0.0096, "nll": 31669.15, "success": true}}.
- Batter F1: train=[2023] -> test=2024; n_train=47,983, n_test=48,116, test dates=2024-03-20..2024-09-29, ET dates=184, games=2,395, batter-games=651 unique batters, overlap=0, train_before_test=True.
- Batter F2: train=[2023, 2024] -> test=2025; n_train=96,099, n_test=36,489, test dates=2025-03-18..2025-08-16, ET dates=141, games=1,824, batter-games=638 unique batters, overlap=0, train_before_test=True.

## 5. Kalshi 2026 KXMLBKS F3 right-tail ceiling accounting

- Panel audit: {"raw_mapped_rows": 31815, "dnp_or_unmatched_rows": 429, "valid_result_rows": 31386, "result_vs_box_inconsistent": 0, "after_spread_ask_dnp_filters": 28604, "et_dates": 184, "games": 2379, "pitchers": 273, "date_min": "2026-03-25", "date_max": "2026-09-27", "quote_hrs_before_median": 0.25, "rung_family_counts": {"high_alt": 10422, "alt_below": 9565, "normal_line": 4429, "alt_plus1": 4188}, "k_line_counts": {"1": 48, "2": 1504, "3": 3132, "4": 3842, "5": 4120, "6": 4143, "7": 3997, "8": 3422, "9": 2308, "10": 1304, "11": 538, "12": 193, "13": 48, "14": 5}, "price_band_counts": {"10-20c": 4268, "20-35c": 4268, "35-50c": 3663, "5-10c": 3742, "<5c": 923, ">50c": 11740}}
- **Right-tail rung families** (normal_line = rung with pregame mid closest to 0.50 per pitcher-game; high_alt = >=+2 K above normal line; ask = real Kalshi YES ask; fee = exact ceil(7*p*(1-p))/100; ROI = fee-adjusted taker ROI per $1 contract):

| family | n | player-games | games | ET dates | YES hit | mean ask | mean mid | hit-ask | mean fee | ROI | mean p_model(K_CEILING) | mean p_model(K_INTERACT) | brier model K_CEILING | brier mid | logloss model K_CEILING | logloss mid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| normal_line | 4429 | 4427 | 2379 | 184 | 0.4949 | 0.5036 | 0.4967 | -0.0087 | 0.0200 | -5.48% | 0.5133 | 0.5100 | 0.2572 | 0.2467 | 0.7102 | 0.6869 |
| alt_below | 9565 | 4110 | 2302 | 184 | 0.7850 | 0.7956 | 0.7851 | -0.0105 | 0.0155 | -3.21% | 0.7865 | 0.7844 | 0.1623 | 0.1572 | 0.5013 | 0.4852 |
| alt_plus1 | 4188 | 4186 | 2334 | 184 | 0.3245 | 0.3283 | 0.3201 | -0.0038 | 0.0200 | -6.84% | 0.3545 | 0.3513 | 0.2269 | 0.2173 | 0.6473 | 0.6257 |
| high_alt | 10422 | 4251 | 2345 | 184 | 0.1248 | 0.1271 | 0.1179 | -0.0023 | 0.0124 | -10.56% | 0.1537 | 0.1517 | 0.1108 | 0.1059 | 0.3776 | 0.3615 |

- **Each high alt rung (delta above normal):**

| cell | n | player-games | games | ET dates | hit | mean ask | hit-ask | fee | ROI | mean p(K_INTERACT) | brier model | brier mid | logloss model | logloss mid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| high_alt_plus2 | 4025 | 4023 | 2290 | 184 | 0.1901 | 0.1916 | -0.0016 | 0.0163 | -8.58% | 0.2205 | 0.1603 | 0.1532 | 0.5036 | 0.4839 |
| high_alt_plus3 | 3877 | 3875 | 2255 | 184 | 0.1006 | 0.1032 | -0.0026 | 0.0101 | -11.15% | 0.1290 | 0.0941 | 0.0902 | 0.3404 | 0.3253 |
| high_alt_plus4plus | 2520 | 2303 | 1711 | 184 | 0.0579 | 0.0610 | -0.0031 | 0.0100 | -18.39% | 0.0765 | 0.0565 | 0.0545 | 0.2311 | 0.2217 |
| k_line_ge7 | 11815 | 4165 | 2342 | 184 | 0.1782 | 0.1783 | -0.0002 | 0.0137 | -7.25% | 0.1934 | 0.1322 | 0.1288 | 0.4262 | 0.4143 |

- Per-k_line table (k=1..14): {"1": {"n": 48, "hit": 0.8958, "ask": 0.9123, "mid": 0.902, "roi": -0.0293, "brier_mid": 0.0949}, "2": {"n": 1504, "hit": 0.891, "ask": 0.9002, "mid": 0.8886, "roi": -0.0219, "brier_mid": 0.0931}, "3": {"n": 3132, "hit": 0.8158, "ask": 0.825, "mid": 0.8144, "roi": -0.028, "brier_mid": 0.1399}, "4": {"n": 3842, "hit": 0.6838, "ask": 0.6919, "mid": 0.6827, "roi": -0.0368, "brier_mid": 0.1959}, "5": {"n": 4120, "hit": 0.5187, "ask": 0.5346, "mid": 0.5265, "roi": -0.0636, "brier_mid": 0.2205}, "6": {"n": 4143, "hit": 0.3751, "ask": 0.3838, "mid": 0.3757, "roi": -0.0686, "brier_mid": 0.2041}, "7": {"n": 3997, "hit": 0.2552, "ask": 0.2562, "mid": 0.2474, "roi": -0.0632, "brier_mid": 0.165}, "8": {"n": 3422, "hit": 0.1695, "ask": 0.1727, "mid": 0.1637, "roi": -0.0907, "brier_mid": 0.1279}, "9": {"n": 2308, "hit": 0.1404, "ask": 0.1279, "mid": 0.1185, "roi": 0.0031, "brier_mid": 0.1145}, "10": {"n": 1304, "hit": 0.0982, "ask": 0.1016, "mid": 0.0919, "roi": -0.1293, "brier_mid": 0.085}, "11": {"n": 538, "hit": 0.0762, "ask": 0.0866, "mid": 0.0768, "roi": -0.2168, "brier_mid": 0.0697}, "12": {"n": 193, "hit": 0.057, "ask": 0.075, "mid": 0.065, "roi": -0.3313, "brier_mid": 0.0538}, "13": {"n": 48, "hit": 0.0208, "ask": 0.0656, "mid": 0.0556, "roi": -0.7245, "brier_mid": 0.0215}, "14": {"n": 5, "hit": 0.0, "ask": 0.062, "mid": 0.056, "roi": -1.0, "brier_mid": 0.0033}}
- **Tail calibration (high_alt):** {"n": 10422, "mean_p_model_K_CEILING": 0.15370615840029156, "mean_p_model_K_INTERACT": 0.1516597331674921, "realized": 0.12483208597198235, "mean_mid": 0.11786077528305508, "reliability_slope_K_INTERACT": 0.46451025605423574, "reliability_slope_K_CEILING": 0.4567360037505263}
- **Exceedance ratio (empirical YES hit / market-implied mid) by k_line:** {"6": {"n": 4143, "emp": 0.3751, "mid": 0.3757, "excess_vs_mid": 0.998}, "7": {"n": 3997, "emp": 0.2552, "mid": 0.2474, "excess_vs_mid": 1.032}, "8": {"n": 3422, "emp": 0.1695, "mid": 0.1637, "excess_vs_mid": 1.035}, "9": {"n": 2308, "emp": 0.1404, "mid": 0.1185, "excess_vs_mid": 1.185}, "10": {"n": 1304, "emp": 0.0982, "mid": 0.0919, "excess_vs_mid": 1.068}, "11": {"n": 538, "emp": 0.0762, "mid": 0.0768, "excess_vs_mid": 0.992}, "12": {"n": 193, "emp": 0.057, "mid": 0.065, "excess_vs_mid": 0.877}, "13": {"n": 48, "emp": 0.0208, "mid": 0.0556, "excess_vs_mid": 0.375}, "14": {"n": 5, "emp": 0.0, "mid": 0.056, "excess_vs_mid": null}}
- **Skewness (pitcher-games):** {"empirical": {"n": 4427, "mean": 4.9001581206234475, "skew": 0.4560814171639277}, "market_implied": {"mean": 0.0, "skew": null}, "model_implied_K_INTERACT": {"mean": 0.0, "skew": null}, "note": "Market-implied distribution reconstructed from mean Kalshi mid survival across rungs 1..14 on spread<=0.05 rows."}
- **Price-matched placebo cells:**

| cell | n_cand | hit_cand | ask_cand | ROI_cand | n_plac | hit_plac | ask_plac | ROI_plac | brier_model_cand | brier_mid_cand | brier_model_plac | brier_mid_plac |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| high_csw_high_rung | 4193 | 0.1321 | 0.1309 | -7.98% | 3998 | 0.1233 | 0.1244 | -9.82% | 0.1136 | 0.1104 | 0.1115 | 0.1059 |
| high_stuff_high_rung | 4995 | 0.1325 | 0.1312 | -7.87% | 3646 | 0.1138 | 0.1224 | -15.38% | 0.1137 | 0.1109 | 0.1042 | 0.0988 |
| high_opp_whiff_high_rung | 3573 | 0.1287 | 0.1301 | -9.83% | 3573 | 0.1296 | 0.1302 | -9.27% | 0.1169 | 0.1096 | 0.1099 | 0.1082 |
| wide_ump_high_rung | 7753 | 0.1228 | 0.1273 | -12.13% | 671 | 0.1386 | 0.1269 | -0.55% | 0.1098 | 0.1043 | 0.1180 | 0.1144 |
| model_edge_ge2c_K_CEILING | 5651 | 0.1256 | 0.1267 | -9.67% | 3228 | 0.1258 | 0.1365 | -15.83% | 0.1141 | 0.1065 | 0.1084 | 0.1065 |
| model_edge_ge2c_K_INTERACT | 5480 | 0.1254 | 0.1269 | -9.97% | 3333 | 0.1287 | 0.1363 | -13.75% | 0.1142 | 0.1063 | 0.1108 | 0.1091 |

## 6. K F3 market OOS vs Kalshi mid / real ask (cluster 95% CI, B=2000)

| group | fold | variant | metric | baseline | family | cluster | n | model | base | gain | 95% CI | p | q_BH | q_Holm |
|---|---|---|---|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|
| k_f3_market | F3 | K_CEILING | brier | B1_market_close_mid | high_alt | gid | 10422 | 0.1108 | 0.1059 | -0.0049 | [-0.0062, -0.0035] | 1.0000 | 1.0000 | 1.0000 |
| k_f3_market | F3 | K_CEILING | brier | B1_market_close_mid | high_alt | date | 10422 | 0.1108 | 0.1059 | -0.0049 | [-0.0063, -0.0036] | 1.0000 | 1.0000 | 1.0000 |
| k_f3_market | F3 | K_CEILING | logloss | B1_market_close_mid | high_alt | gid | 10422 | 0.3776 | 0.3615 | -0.0161 | [-0.0208, -0.0106] | 1.0000 | 1.0000 | 1.0000 |
| k_f3_market | F3 | K_CEILING | logloss | B1_market_close_mid | high_alt | date | 10422 | 0.3776 | 0.3615 | -0.0161 | [-0.0211, -0.0111] | 1.0000 | 1.0000 | 1.0000 |
| k_f3_market | F3 | K_CEILING | brier | B1_real_ask | high_alt | gid | 10422 | 0.1108 | 0.1058 | -0.0050 | [-0.0062, -0.0037] | 1.0000 | 1.0000 | 1.0000 |
| k_f3_market | F3 | K_CEILING | brier | B1_real_ask | high_alt | date | 10422 | 0.1108 | 0.1058 | -0.0050 | [-0.0063, -0.0038] | 1.0000 | 1.0000 | 1.0000 |
| k_f3_market | F3 | K_CEILING | logloss | B1_real_ask | high_alt | gid | 10422 | 0.3776 | 0.3606 | -0.0169 | [-0.0214, -0.0117] | 1.0000 | 1.0000 | 1.0000 |
| k_f3_market | F3 | K_CEILING | logloss | B1_real_ask | high_alt | date | 10422 | 0.3776 | 0.3606 | -0.0169 | [-0.0217, -0.0124] | 1.0000 | 1.0000 | 1.0000 |
| k_f3_market | F3 | K_INTERACT | brier | B1_market_close_mid | high_alt | gid | 10422 | 0.1106 | 0.1059 | -0.0047 | [-0.0059, -0.0033] | 1.0000 | 1.0000 | 1.0000 |
| k_f3_market | F3 | K_INTERACT | brier | B1_market_close_mid | high_alt | date | 10422 | 0.1106 | 0.1059 | -0.0047 | [-0.0060, -0.0033] | 1.0000 | 1.0000 | 1.0000 |
| k_f3_market | F3 | K_INTERACT | logloss | B1_market_close_mid | high_alt | gid | 10422 | 0.3770 | 0.3615 | -0.0155 | [-0.0202, -0.0101] | 1.0000 | 1.0000 | 1.0000 |
| k_f3_market | F3 | K_INTERACT | logloss | B1_market_close_mid | high_alt | date | 10422 | 0.3770 | 0.3615 | -0.0155 | [-0.0205, -0.0105] | 1.0000 | 1.0000 | 1.0000 |
| k_f3_market | F3 | K_INTERACT | brier | B1_real_ask | high_alt | gid | 10422 | 0.1106 | 0.1058 | -0.0048 | [-0.0060, -0.0034] | 1.0000 | 1.0000 | 1.0000 |
| k_f3_market | F3 | K_INTERACT | brier | B1_real_ask | high_alt | date | 10422 | 0.1106 | 0.1058 | -0.0048 | [-0.0061, -0.0035] | 1.0000 | 1.0000 | 1.0000 |
| k_f3_market | F3 | K_INTERACT | logloss | B1_real_ask | high_alt | gid | 10422 | 0.3770 | 0.3606 | -0.0164 | [-0.0209, -0.0113] | 1.0000 | 1.0000 | 1.0000 |
| k_f3_market | F3 | K_INTERACT | logloss | B1_real_ask | high_alt | date | 10422 | 0.3770 | 0.3606 | -0.0164 | [-0.0211, -0.0116] | 1.0000 | 1.0000 | 1.0000 |

- **ROI cells (real YES ask, exact fee, n>=50 gate):**

| cell | cluster | n | hit | mean ask | fee | ROI | 95% CI | p | q_BH |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|
| high_alt_K_CEILING | gid | 10422 | 0.1248 | 0.1271 | 0.0124 | -10.56% | [-0.1627, -0.0428] | 0.9995 | 1.0000 |
| high_alt_K_INTERACT | gid | 10422 | 0.1248 | 0.1271 | 0.0124 | -10.56% | [-0.1627, -0.0428] | 0.9995 | 1.0000 |
| normal_line_K_INTERACT | gid | 4429 | 0.4949 | 0.5036 | 0.0200 | -5.48% | [-0.0829, -0.0267] | 1.0000 | 1.0000 |
| high_csw_high_rung | gid | 4193 | 0.1321 | 0.1309 | 0.0127 | -7.98% | [-0.1766, 0.0255] | 0.9380 | 1.0000 |
| high_stuff_high_rung | gid | 4995 | 0.1325 | 0.1312 | 0.0127 | -7.87% | [-0.1673, 0.0174] | 0.9495 | 1.0000 |
| high_opp_whiff_high_rung | gid | 3573 | 0.1287 | 0.1301 | 0.0126 | -9.83% | [-0.2018, 0.0132] | 0.9615 | 1.0000 |
| wide_ump_high_rung | gid | 7753 | 0.1228 | 0.1273 | 0.0124 | -12.13% | [-0.1917, -0.0483] | 0.9990 | 1.0000 |
| model_edge_ge2c_K_CEILING | gid | 5651 | 0.1256 | 0.1267 | 0.0124 | -9.67% | [-0.1799, -0.0091] | 0.9880 | 1.0000 |
| model_edge_ge2c_K_INTERACT | gid | 5480 | 0.1254 | 0.1269 | 0.0124 | -9.97% | [-0.1804, -0.0171] | 0.9930 | 1.0000 |

## 7. Batter TB / HR right-tail ceilings (F1/F2 outcomes; no local market prices)

| fold | target | variant | rung | n | games | ET dates | hit | mean p_model | p_prior | brier model | brier prior | logloss model | logloss prior | calib slope |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | tb | BAT_BASE | 2 | 48116 | 2395 | 184 | 0.3266 | 0.3273 | 0.3413 | 0.2151 | 0.2202 | 0.6205 | 0.6323 | 0.9755 |
| F1 | tb | BAT_BASE | 3 | 48116 | 2395 | 184 | 0.1869 | 0.1864 | 0.1998 | 0.1490 | 0.1522 | 0.4717 | 0.4823 | 0.9191 |
| F1 | tb | BAT_BASE | 4 | 48116 | 2395 | 184 | 0.1317 | 0.1068 | 0.1421 | 0.1130 | 0.1145 | 0.3849 | 0.3901 | 0.9804 |
| F1 | tb | BAT_BASE | 5 | 48116 | 2395 | 184 | 0.0622 | 0.0616 | 0.0669 | 0.0576 | 0.0584 | 0.2268 | 0.2332 | 0.8751 |
| F1 | tb | BAT_CEILING | 2 | 48116 | 2395 | 184 | 0.3266 | 0.5624 | 0.3413 | 0.2794 | 0.2202 | 0.7568 | 0.6323 | 0.3955 |
| F1 | tb | BAT_CEILING | 3 | 48116 | 2395 | 184 | 0.1869 | 0.4253 | 0.1998 | 0.2167 | 0.1522 | 0.6218 | 0.4823 | 0.3124 |
| F1 | tb | BAT_CEILING | 4 | 48116 | 2395 | 184 | 0.1317 | 0.3243 | 0.1421 | 0.1604 | 0.1145 | 0.4991 | 0.3901 | 0.2683 |
| F1 | tb | BAT_CEILING | 5 | 48116 | 2395 | 184 | 0.0622 | 0.2492 | 0.0669 | 0.1036 | 0.0584 | 0.3638 | 0.2332 | 0.1845 |
| F1 | hr | BAT_BASE | 1 | 48116 | 2395 | 184 | 0.1052 | 0.1099 | 0.1130 | 0.0924 | 0.0942 | 0.3273 | 0.3366 | 0.8497 |
| F1 | hr | BAT_CEILING | 1 | 48116 | 2395 | 184 | 0.1052 | 0.4191 | 0.1130 | 0.2143 | 0.0942 | 0.6214 | 0.3366 | 0.2028 |
| F2 | tb | BAT_BASE | 2 | 36489 | 1824 | 141 | 0.3287 | 0.3313 | 0.3340 | 0.2152 | 0.2207 | 0.6204 | 0.6333 | 1.0533 |
| F2 | tb | BAT_BASE | 3 | 36489 | 1824 | 141 | 0.1887 | 0.1894 | 0.1934 | 0.1499 | 0.1531 | 0.4736 | 0.4843 | 0.9445 |
| F2 | tb | BAT_BASE | 4 | 36489 | 1824 | 141 | 0.1329 | 0.1088 | 0.1369 | 0.1136 | 0.1153 | 0.3851 | 0.3920 | 1.0568 |
| F2 | tb | BAT_BASE | 5 | 36489 | 1824 | 141 | 0.0633 | 0.0629 | 0.0646 | 0.0586 | 0.0593 | 0.2298 | 0.2358 | 0.8422 |
| F2 | tb | BAT_CEILING | 2 | 36489 | 1824 | 141 | 0.3287 | 0.3453 | 0.3340 | 0.2153 | 0.2207 | 0.6206 | 0.6333 | 0.9407 |
| F2 | tb | BAT_CEILING | 3 | 36489 | 1824 | 141 | 0.1887 | 0.2022 | 0.1934 | 0.1501 | 0.1531 | 0.4740 | 0.4843 | 0.8250 |
| F2 | tb | BAT_CEILING | 4 | 36489 | 1824 | 141 | 0.1329 | 0.1192 | 0.1369 | 0.1131 | 0.1153 | 0.3830 | 0.3920 | 0.9008 |
| F2 | tb | BAT_CEILING | 5 | 36489 | 1824 | 141 | 0.0633 | 0.0709 | 0.0646 | 0.0587 | 0.0593 | 0.2305 | 0.2358 | 0.6846 |
| F2 | hr | BAT_BASE | 1 | 36489 | 1824 | 141 | 0.1061 | 0.1110 | 0.1091 | 0.0928 | 0.0949 | 0.3277 | 0.3384 | 0.9121 |
| F2 | hr | BAT_CEILING | 1 | 36489 | 1824 | 141 | 0.1061 | 0.1223 | 0.1091 | 0.0933 | 0.0949 | 0.3289 | 0.3384 | 0.7351 |

- Batter skewness: {"F1_tb": {"empirical_mean": 1.3399077230027434, "empirical_skew": 1.6943060016604552, "prior_implied_mean": 1.3665286144578312, "prior_implied_skew": 1.4334264050982897, "market_implied": null, "note": "Market-implied tail unavailable (no local MLB batter-prop prices); prior-implied tail reported instead."}, "F1_hr": {"empirical_mean": 0.11175076897497714, "empirical_skew": 3.0529503637637134, "prior_implied_mean": 0.10674782243677197, "prior_implied_skew": 2.5470330345399113, "market_implied": null, "note": "Market-implied tail unavailable (no local MLB batter-prop prices); prior-implied tail reported instead."}, "F2_tb": {"empirical_mean": 1.3543807722875387, "empirical_skew": 1.755430283
- Batter F3 2026: {"status": "INCONCLUSIVE", "reason": "No 2026 batter-game TB/HR outcomes locally (sc_batter_game covers 2023-2025 only); no local MLB batter-prop market prices (Kalshi KXMLBHIT/HR/HRR/TB candle folders empty; fs_parlay_legs/odds_hist MLB rows=0; odds_api_historical has no sport=mlb). Batter market gate INCONCLUSIVE / forward-shadow pending 2027 spring."}
- Batter F1/F2 formal tests (BAT_CEILING vs B0_prior):

| fold | target | metric | baseline | family | cluster | n | model | base | gain | 95% CI | p | q_BH |
|---|---|---|---|---|---|---:|---:|---:|---:|---|---:|---:|
| F1 | tb_right_tail | brier | B0_prior | tb_right_tail | gid | 144348 | 0.1602 | 0.1083 | -0.0519 | [-0.0535, -0.0503] | 1.0000 | 1.0000 |
| F1 | tb_right_tail | brier | B0_prior | tb_right_tail | date | 144348 | 0.1602 | 0.1083 | -0.0519 | [-0.0537, -0.0500] | 1.0000 | 1.0000 |
| F1 | tb_right_tail | logloss | B0_prior | tb_right_tail | gid | 144348 | 0.4949 | 0.3685 | -0.1263 | [-0.1305, -0.1221] | 1.0000 | 1.0000 |
| F1 | tb_right_tail | logloss | B0_prior | tb_right_tail | date | 144348 | 0.4949 | 0.3685 | -0.1263 | [-0.1310, -0.1216] | 1.0000 | 1.0000 |
| F1 | hr_right_tail | brier | B0_prior | hr_right_tail | gid | 48116 | 0.2143 | 0.0942 | -0.1201 | [-0.1227, -0.1175] | 1.0000 | 1.0000 |
| F1 | hr_right_tail | brier | B0_prior | hr_right_tail | date | 48116 | 0.2143 | 0.0942 | -0.1201 | [-0.1232, -0.1169] | 1.0000 | 1.0000 |
| F1 | hr_right_tail | logloss | B0_prior | hr_right_tail | gid | 48116 | 0.6214 | 0.3366 | -0.2848 | [-0.2915, -0.2781] | 1.0000 | 1.0000 |
| F1 | hr_right_tail | logloss | B0_prior | hr_right_tail | date | 48116 | 0.6214 | 0.3366 | -0.2848 | [-0.2925, -0.2770] | 1.0000 | 1.0000 |
| F2 | tb_right_tail | brier | B0_prior | tb_right_tail | gid | 109467 | 0.1073 | 0.1092 | 0.0019 | [0.0015, 0.0022] | 0.0005 | 0.0015 |
| F2 | tb_right_tail | brier | B0_prior | tb_right_tail | date | 109467 | 0.1073 | 0.1092 | 0.0019 | [0.0015, 0.0023] | 0.0005 | 0.0015 |
| F2 | tb_right_tail | logloss | B0_prior | tb_right_tail | gid | 109467 | 0.3625 | 0.3707 | 0.0082 | [0.0067, 0.0096] | 0.0005 | 0.0015 |
| F2 | tb_right_tail | logloss | B0_prior | tb_right_tail | date | 109467 | 0.3625 | 0.3707 | 0.0082 | [0.0067, 0.0098] | 0.0005 | 0.0015 |
| F2 | hr_right_tail | brier | B0_prior | hr_right_tail | gid | 36489 | 0.0933 | 0.0949 | 0.0016 | [0.0011, 0.0021] | 0.0005 | 0.0015 |
| F2 | hr_right_tail | brier | B0_prior | hr_right_tail | date | 36489 | 0.0933 | 0.0949 | 0.0016 | [0.0011, 0.0021] | 0.0005 | 0.0015 |
| F2 | hr_right_tail | logloss | B0_prior | hr_right_tail | gid | 36489 | 0.3289 | 0.3384 | 0.0095 | [0.0077, 0.0113] | 0.0005 | 0.0015 |
| F2 | hr_right_tail | logloss | B0_prior | hr_right_tail | date | 36489 | 0.3289 | 0.3384 | 0.0095 | [0.0078, 0.0114] | 0.0005 | 0.0015 |

## 8. K outcome-only folds (2024/2025/2026) vs B0_prior

| fold | variant | rung | n | hit | mean p_model | p_prior | brier model | brier prior | logloss model | logloss prior |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | K_BASE | 5 | 4789 | 0.5260 | 0.5034 | 0.5255 | 0.2242 | 0.2493 | 0.6387 | 0.6918 |
| F1 | K_BASE | 6 | 4789 | 0.3805 | 0.3584 | 0.3706 | 0.2099 | 0.2358 | 0.6067 | 0.6645 |
| F1 | K_BASE | 7 | 4789 | 0.2433 | 0.2408 | 0.2455 | 0.1662 | 0.1841 | 0.5061 | 0.5548 |
| F1 | K_BASE | 8 | 4789 | 0.1460 | 0.1539 | 0.1474 | 0.1149 | 0.1247 | 0.3776 | 0.4156 |
| F1 | K_BASE | 9 | 4789 | 0.0783 | 0.0942 | 0.0876 | 0.0694 | 0.0723 | 0.2501 | 0.2752 |
| F1 | K_BASE | 10 | 4789 | 0.0382 | 0.0556 | 0.0460 | 0.0373 | 0.0368 | 0.1528 | 0.1630 |
| F1 | K_CEILING | 5 | 4789 | 0.5260 | 0.4970 | 0.5255 | 0.3190 | 0.2493 | 1.4604 | 0.6918 |
| F1 | K_CEILING | 6 | 4789 | 0.3805 | 0.4199 | 0.3706 | 0.3038 | 0.2358 | 1.4337 | 0.6645 |
| F1 | K_CEILING | 7 | 4789 | 0.2433 | 0.3568 | 0.2455 | 0.2796 | 0.1841 | 1.3426 | 0.5548 |
| F1 | K_CEILING | 8 | 4789 | 0.1460 | 0.3065 | 0.1474 | 0.2484 | 0.1247 | 1.1737 | 0.4156 |
| F1 | K_CEILING | 9 | 4789 | 0.0783 | 0.2663 | 0.0876 | 0.2166 | 0.0723 | 0.9520 | 0.2752 |
| F1 | K_CEILING | 10 | 4789 | 0.0382 | 0.2338 | 0.0460 | 0.1894 | 0.0368 | 0.7694 | 0.1630 |
| F1 | K_INTERACT | 5 | 4789 | 0.5260 | 0.4872 | 0.5255 | 0.3168 | 0.2493 | 1.4148 | 0.6918 |
| F1 | K_INTERACT | 6 | 4789 | 0.3805 | 0.4077 | 0.3706 | 0.2996 | 0.2358 | 1.3850 | 0.6645 |
| F1 | K_INTERACT | 7 | 4789 | 0.2433 | 0.3427 | 0.2455 | 0.2720 | 0.1841 | 1.2848 | 0.5548 |
| F1 | K_INTERACT | 8 | 4789 | 0.1460 | 0.2909 | 0.1474 | 0.2372 | 0.1247 | 1.1121 | 0.4156 |
| F1 | K_INTERACT | 9 | 4789 | 0.0783 | 0.2497 | 0.0876 | 0.2027 | 0.0723 | 0.8922 | 0.2752 |
| F1 | K_INTERACT | 10 | 4789 | 0.0382 | 0.2166 | 0.0460 | 0.1739 | 0.0368 | 0.7104 | 0.1630 |
| F2 | K_BASE | 5 | 4799 | 0.5178 | 0.4894 | 0.5258 | 0.2233 | 0.2497 | 0.6362 | 0.6926 |
| F2 | K_BASE | 6 | 4799 | 0.3607 | 0.3367 | 0.3755 | 0.2045 | 0.2308 | 0.5955 | 0.6543 |
| F2 | K_BASE | 7 | 4799 | 0.2311 | 0.2155 | 0.2444 | 0.1582 | 0.1779 | 0.4883 | 0.5411 |
| F2 | K_BASE | 8 | 4799 | 0.1427 | 0.1294 | 0.1467 | 0.1106 | 0.1224 | 0.3692 | 0.4100 |
| F2 | K_BASE | 9 | 4799 | 0.0771 | 0.0734 | 0.0830 | 0.0659 | 0.0712 | 0.2414 | 0.2719 |
| F2 | K_BASE | 10 | 4799 | 0.0400 | 0.0396 | 0.0421 | 0.0360 | 0.0384 | 0.1450 | 0.1680 |
| F2 | K_CEILING | 5 | 4799 | 0.5178 | 0.5378 | 0.5258 | 0.2258 | 0.2497 | 0.6420 | 0.6926 |
| F2 | K_CEILING | 6 | 4799 | 0.3607 | 0.3853 | 0.3755 | 0.2086 | 0.2308 | 0.6059 | 0.6543 |
| F2 | K_CEILING | 7 | 4799 | 0.2311 | 0.2580 | 0.2444 | 0.1626 | 0.1779 | 0.5011 | 0.5411 |
| F2 | K_CEILING | 8 | 4799 | 0.1427 | 0.1626 | 0.1467 | 0.1141 | 0.1224 | 0.3818 | 0.4100 |
| F2 | K_CEILING | 9 | 4799 | 0.0771 | 0.0970 | 0.0830 | 0.0679 | 0.0712 | 0.2505 | 0.2719 |
| F2 | K_CEILING | 10 | 4799 | 0.0400 | 0.0552 | 0.0421 | 0.0370 | 0.0384 | 0.1514 | 0.1680 |
| F2 | K_INTERACT | 5 | 4799 | 0.5178 | 0.5368 | 0.5258 | 0.2261 | 0.2497 | 0.6426 | 0.6926 |
| F2 | K_INTERACT | 6 | 4799 | 0.3607 | 0.3843 | 0.3755 | 0.2092 | 0.2308 | 0.6070 | 0.6543 |
| F2 | K_INTERACT | 7 | 4799 | 0.2311 | 0.2571 | 0.2444 | 0.1628 | 0.1779 | 0.5015 | 0.5411 |
| F2 | K_INTERACT | 8 | 4799 | 0.1427 | 0.1618 | 0.1467 | 0.1142 | 0.1224 | 0.3821 | 0.4100 |
| F2 | K_INTERACT | 9 | 4799 | 0.0771 | 0.0963 | 0.0830 | 0.0678 | 0.0712 | 0.2505 | 0.2719 |
| F2 | K_INTERACT | 10 | 4799 | 0.0400 | 0.0546 | 0.0421 | 0.0369 | 0.0384 | 0.1515 | 0.1680 |
| F3 | K_BASE | 5 | 4801 | 0.4959 | 0.4980 | 0.5231 | 0.2181 | 0.2507 | 0.6231 | 0.6946 |
| F3 | K_BASE | 6 | 4801 | 0.3489 | 0.3475 | 0.3706 | 0.1988 | 0.2276 | 0.5809 | 0.6478 |
| F3 | K_BASE | 7 | 4801 | 0.2272 | 0.2266 | 0.2399 | 0.1542 | 0.1758 | 0.4761 | 0.5364 |
| F3 | K_BASE | 8 | 4801 | 0.1318 | 0.1391 | 0.1454 | 0.1027 | 0.1146 | 0.3444 | 0.3906 |
| F3 | K_BASE | 9 | 4801 | 0.0792 | 0.0810 | 0.0810 | 0.0668 | 0.0729 | 0.2435 | 0.2767 |
| F3 | K_BASE | 10 | 4801 | 0.0381 | 0.0450 | 0.0414 | 0.0345 | 0.0367 | 0.1412 | 0.1621 |
| F3 | K_CEILING | 5 | 4801 | 0.4959 | 0.5233 | 0.5231 | 0.2181 | 0.2507 | 0.6220 | 0.6946 |
| F3 | K_CEILING | 6 | 4801 | 0.3489 | 0.3731 | 0.3706 | 0.1995 | 0.2276 | 0.5813 | 0.6478 |
| F3 | K_CEILING | 7 | 4801 | 0.2272 | 0.2489 | 0.2399 | 0.1545 | 0.1758 | 0.4766 | 0.5364 |
| F3 | K_CEILING | 8 | 4801 | 0.1318 | 0.1564 | 0.1454 | 0.1034 | 0.1146 | 0.3463 | 0.3906 |
| F3 | K_CEILING | 9 | 4801 | 0.0792 | 0.0933 | 0.0810 | 0.0672 | 0.0729 | 0.2444 | 0.2767 |
| F3 | K_CEILING | 10 | 4801 | 0.0381 | 0.0531 | 0.0414 | 0.0347 | 0.0367 | 0.1417 | 0.1621 |
| F3 | K_INTERACT | 5 | 4801 | 0.4959 | 0.5206 | 0.5231 | 0.2180 | 0.2507 | 0.6219 | 0.6946 |
| F3 | K_INTERACT | 6 | 4801 | 0.3489 | 0.3705 | 0.3706 | 0.1993 | 0.2276 | 0.5809 | 0.6478 |
| F3 | K_INTERACT | 7 | 4801 | 0.2272 | 0.2465 | 0.2399 | 0.1544 | 0.1758 | 0.4764 | 0.5364 |
| F3 | K_INTERACT | 8 | 4801 | 0.1318 | 0.1546 | 0.1454 | 0.1033 | 0.1146 | 0.3460 | 0.3906 |
| F3 | K_INTERACT | 9 | 4801 | 0.0792 | 0.0919 | 0.0810 | 0.0672 | 0.0729 | 0.2445 | 0.2767 |
| F3 | K_INTERACT | 10 | 4801 | 0.0381 | 0.0522 | 0.0414 | 0.0347 | 0.0367 | 0.1414 | 0.1621 |

- K outcome right-tail formal tests (r>=7, B0_prior): [{"fold": "F1", "variant": "K_CEILING", "metric": "brier", "cluster": "gid", "n": 19156, "gain": -0.12904, "ci": [-0.13831, -0.11971], "p": 1.0, "q_bh": 1.0}, {"fold": "F1", "variant": "K_CEILING", "metric": "brier", "cluster": "date", "n": 19156, "gain": -0.12904, "ci": [-0.13809, -0.1203], "p": 1.0, "q_bh": 1.0}, {"fold": "F1", "variant": "K_CEILING", "metric": "logloss", "cluster": "gid", "n": 19156, "gain": -0.70726, "ci": [-0.75561, -0.66005], "p": 1.0, "q_bh": 1.0}, {"fold": "F1", "variant": "K_CEILING", "metric": "logloss", "cluster": "date", "n": 19156, "gain": -0.70726, "ci": [-0.75535, -0.65722], "p": 1.0, "q_bh": 1.0}, {"fold": "F1", "variant": "K_INTERACT", "metric": "brier", "cluster": "gid", "n": 19156, "gain": -0.117, "ci": [-0.12592, -0.10807], "p": 1.0, "q_bh": 1.0}, {"fold": "F1", "variant": "K_INTERACT", "metric": "brier", "cluster": "date", "n": 19156, "gain": -0.117, "ci": [-0.1256, -0.1084], "p": 1.0, "q_bh": 1.0}, {"fold": "F1", "variant": "K_INTERACT", "metric": "logloss", "cluster": "gid", "n": 19156, "gain": -0.64773, "ci": [-0.69425, -0.60169], "p": 1.0, "q_bh": 1.0}, {"fold": "F1", "variant": "K_INTERACT", "metric": "logloss", "cluster": "date", "n": 19156, "gain": -0.64773, "ci": [-0.69375, -0.59871], "p": 1.0, "q_bh": 1.0}, {"fold": "F2", "variant": "K_CEILING", "metric": "brier", "cluster": "gid", "n": 19196, "gain": 0.00706, "ci": [0.00479, 0.00945], "p": 0.0004997501249375312, "q_bh": 0.001540896218557388}, {"fold": "F2", "variant": "K_CEILING", "metric": "brier", "cluster": "date", "n": 19196, "gain": 0.00706, "ci": [0.00469, 0.00942], "p":

## 9. Feature discovery sweep (diagnostic family, own BH/Holm)

- K creative candidates: [{"group": "k_sweep", "candidate": "c_csw_x_ump_zone", "summary": true, "pass_F1": true, "pass_F2": true, "pass_F3": true, "pass_F1_F2": true}, {"group": "k_sweep", "candidate": "c_stuff_x_opp_whiff", "summary": true, "pass_F1": true, "pass_F2": true, "pass_F3": true, "pass_F1_F2": true}, {"group": "k_sweep", "candidate": "c_csw_x_opp_whiff", "summary": true, "pass_F1": true, "pass_F2": true, "pass_F3": true, "pass_F1_F2": true}, {"group": "k_sweep", "candidate": "c_velo_x_ump_zone", "summary": true, "pass_F1": true, "pass_F2": true, "pass_F3": true, "pass_F1_F2": true}, {"group": "k_sweep", "candidate": "c_leash_x_ump_zone", "summary": true, "pass_F1": true, "pass_F2": true, "pass_F3": true, "pass_F1_F2": true}, {"group": "k_sweep", "candidate": "c_krate_x_leash", "summary": true, "pass_F1": true, "pass_F2": true, "pass_F3": true, "pass_F1_F2": true}, {"group": "k_sweep", "candidate": "c_whiff_x_opp_k", "summary": true, "pass_F1": true, "pass_F2": true, "pass_F3": true, "pass_F1_F2": true}, {"group": "k_sweep", "candidate": "c_stuff_x_ump_zone", "summary": true, "pass_F1": true, "pass_F2": true, "pass_F3": true, "pass_F1_F2": true}, {"group": "k_sweep", "candidate": "c_opp_whiff_x
- Batter creative candidates: [{"group": "batter_sweep", "candidate": "c_barrel_x_flyball_pit", "summary": true, "pass_F1": true, "pass_F2": true, "pass_F1_F2": true}, {"group": "batter_sweep", "candidate": "c_barrel_x_park_weather", "summary": true, "pass_F1": true, "pass_F2": true, "pass_F1_F2": true}, {"group": "batter_sweep", "candidate": "c_hard_x_flyball_pit", "summary": true, "pass_F1": true, "pass_F2": true, "pass_F1_F2": true}, {"group": "batter_sweep", "candidate": "c_barrel_x_windout", "summary": true, "pass_F1": true, "pass_F2": true, "pass_F1_F2": true}, {"group": "batter_sweep", "candidate": "c_barrel_x_temp", "summary": true, "pass_F1": true, "pass_F2": true, "pass_F1_F2": true}, {"group": "batter_sweep", "candidate": "c_tb_x_windout", "summary": true, "pass_F1": true, "pass_F2": true, "pass_F1_F2": true}, {"group": "batter_sweep", "candidate": "c_hr_x_flyball_pit", "summary": true, "pass_F1": true, "pass_F2": true, "pass_F1_F2": true}]

## 10. Frozen evaluator + blind recompute

- Frozen evaluator (primary F3 high_alt K_CEILING vs Kalshi mid): {"variants": {"K_CEILING": {"metrics": {"harness_version": "frozen_evaluator/1.0.1", "n": 10422, "columns_used": {"date": "date", "outcome": "outcome", "p_market": "p_market", "p_model": "p_model", "fee_type": "fee_type", "fee_series": "fee_series", "split": "split", "group": "gid"}, "hit_rate": 0.12483208597198235, "hit_rate_wilson95": [0.11862425542488, 0.13131638189567355], "prob_source": "p_model", "n_prob": 10422, "brier": 0.1108204839294136, "log_loss": 0.377566593568921, "ece_10bin": 0.037018227118564805, "calibration_bins": [{"bin": "[0.0,0.1)", "n": 3531, "mean_pred": 0.063597, "hit_rate": 0.075616}, {"bin": "[0.1,0.2)", "n": 4024, "mean_pred": 0.146035, "hit_rate": 0.125994}, {"bin": "[0.2,0.3)", "n": 2091, "mean_pred": 0.242788, "hit_rate": 0.178862}, {"bin": "[0.3,0.4)", "n": 622, "mean_pred": 0.340073, "hit_rate": 0.20418}, {"bin": "[0.4,0.5)", "n": 126, "mean_pred": 0.439933, "hit_rate": 0.15873}, {"bin": "[0.5,0.6)", "n": 27, "mean_pred": 0.536395, "hit_rate": 0.222222}, {"bin": "[0.6,0.7)", "n": 1, "mean_pred": 0.612253, "hit_rate": 0.0}], "brier_model": 0.1108204839294136, "brier_market": 0.10591344991364422, "brier_skill_vs_market": -0.0463306031459676, "log_loss_
- Blind recompute: {"result": "REPRO_OK_NO_EDGE", "preds": "/workspace/master-betting/research/freebuff_runs/fbq833_work/tmp_preds_fbq833_F3_high_alt_primary.csv", "label_sanity": "OK", "label_sanity_code": null, "label_check": {"label_sanity": "OK", "label_sanity_code": null, "promotion": null, "n": 10422, "checked": true, "corr": 0.17644683039181921, "brier": 0.10591344991364422, "brier_inverse": 0.6939493355402034, "std_p_mkt": 0.06245803118619802, "diagnostic": "label sanity OK: n=10422, corr(p_mkt, y)=0.176447, brier(p_mkt, y)=0.105913, brier(1 - p_mkt, y)=0.693949", "groups": []}, "reproduction_ok": true, "promotion_edge": "FAIL", "brier_skill_vs_market": -0.0463306031459676, "preds_sha256": "8fb5109af9cf84a89263ae7b9cf03a2502ea855b42a858eb602982110eacea30", "claimed": "/workspace/master-betting/research/freebuff_runs/fbq833_work/tmp_claimed_fbq833_F3_high_alt_primary.json", "tol": 0.01, "n_recomputed": 10422, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-03-25 .. 2026-09-27)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 10422, "claimed": 10422.0, "units": "count", "recomputed": 10422, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "b
- Temp prediction/claims CSV/JSON were created only for the evaluator and deleted after verification; no raw `_preds.csv` dump kept because the verdict is not an EDGE/DEPLOYABLE FIX winner (FBQ-667/disk hygiene).

## 11. Verdict rationale and limits

- **Verdict: NO EDGE** (EDGE=False if not met; DEPLOYABLE_FIX=False). EDGE and DEPLOYABLE FIX are structurally blocked because real-vig B1_market_close F1/F2 MLB prop prices and batter prop market prices are absent locally (dual-baseline gate not satisfiable). The testable 2026 KXMLBKS F3 Kalshi-mid gate did not show a BH-significant improvement or positive fee-adjusted ROI; F1/F2 book-baseline, batter market, 2026 batter outcomes and 2027 fold are INCONCLUSIVE / forward-shadow pending.
- **K 2026 F3 (only complete real MLB prop-market panel):** Kalshi KXMLBKS real mid/ask, 184 ET dates, 2,379 games, 273 pitchers; the NB2 ceiling model (CSW%, Stuff+ proxy, opponent whiff, umpire zone, leash, park/weather, interactions) did not clear the dual-baseline requirement; F1/F2 real-vig B1_market_close is absent so EDGE/DEPLOYABLE FIX cannot be certified. ROI cells require >=50 bets and both gid/date cluster 95% CI lower bounds >0 with BH q<=0.05; passing cells=[].
- **Batter TB/HR:** outcomes available 2023-2025 only (F1 test 2024, F2 test 2025 through 2025-08-16); no local market prices exist, so only sharp-close/prior-baseline calibration is reported; 2026 batter outcomes are absent and the 2027 ceiling fold is forward-shadow pending. Never claimable from book/prior prices alone.
- **Dec-2026 secondary forward check:** quote_time_log + results.jsonl global F3 coverage gate is True (23 ET dates, 65,198 legs, 30,799 results) but MLB legs=0 (offseason); MLB Dec-2026 real-ask check is INCONCLUSIVE; forward-shadow capture planned from 2027 spring training.
- **Maker:** shadow_sim MLB rows=0; maker_fill_simulator not applicable; no maker-ROI claim. Read-only SQLite audit only; no live wiring, bets, APIs, secrets, or git commit/push.

## 12. Artifacts and compliance

- Script: `research/freebuff_runs/fbq833_rt_mlb2027_pitcher_k_batter_power_right_tail_ceiling_yes_data_gate.py`
- Metrics JSON: `research/freebuff_runs/fbq833_rt_mlb2027_pitcher_k_batter_power_right_tail_ceiling_yes_data_gate.json`
- Report: `research/freebuff_runs/fbq833_rt_mlb2027_pitcher_k_batter_power_right_tail_ceiling_yes_data_gate.md`
- 5-line verified summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`.
- No raw prediction dump retained (non-EDGE verdict); temp evaluator files deleted.
