# FBQ-832: Right-tail ceiling YES T8 - NCAAF high-alt rushing, receiving and passing ceilings

**Verdict: INCONCLUSIVE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Research only; zero live wiring; zero bets/orders/APIs/secrets; no SQLite writes; no git commit/push.

## 0. Strongest counterargument first
There is no multi-season NCAAF player-stat history on this box (players.jsonl is 2026-10-27 to 2026-12-26, season 2026 only) and no historical NCAAF player prop prices; the fixed F1/F2 walk-forward and frozen prior-season F3 fit cannot be run. Local props cover only Dec 15-26 2026, 9 ET dates, main lines only (no alternate player ladders), and there are zero NCAAF Kalshi prop quotes. In addition, 26 player-markets are absent from the box score (likely DNP or zero-stat games); the primary DNP-excluded panel has hit rate 53.0% vs mean market 50.0%, while counting absent players as zero yields 49.2% vs 50.0%. Bowl opt-outs add roster noise. Any within-2026 book-close result is one-season, non-promotable, and cannot establish an edge.

## 1. Data audit & fail-closed gates (CoS-064 guardrails)
- Players: `data/raw/cfb/players.jsonl` rows=20992, events=314, teams=143, dates=36 (2026-10-27..2026-12-26), seasons=[2026], positions={'QB': 982, 'RUSH_PROXY': 2657, 'REC_PROXY': 2976, 'UNK': 14377}. Proxy position labels: QB/RUSH_PROXY/REC_PROXY/UNK.
- Games: `data/raw/cfb/games.jsonl` rows=336, completed=313, seasons=[2026] (2026-10-27..2027-01-25).
- Summaries/PBP: games_with_summary=313, pbp_events=313, scrimmage_plays=40485, targets_named=16694.
- NCAAF player props (`kind=close` parquet): files=22, total_rows=29088, player_rows=2546, player_markets={'player_pass_yds': 291, 'player_reception_yds': 1430, 'player_rush_yds': 825}, player_events=22, ET_dates=9 ['2026-12-15', '2026-12-16', '2026-12-18', '2026-12-19', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-24', '2026-12-26']; books={'fanduel': 672, 'bovada': 650, 'williamhill_us': 511, 'betonlineag': 506, 'betrivers': 137, 'betmgm': 70}; mean overround=0.0641, mean spread=0.0320; point ranges={'player_pass_yds': {'min': 65.5, 'max': 316.5, 'n_unique': 74}, 'player_rush_yds': {'min': 0.5, 'max': 120.5, 'n_unique': 96}, 'player_reception_yds': {'min': 2.5, 'max': 124.5, 'n_unique': 86}}.
- Two-sided real-vig consensus main-line player-markets=358; DNP/absent player-markets=26; n_books_dist={'1': 33, '2': 128, '3': 136, '4': 59, '5': 2}. **Alternate player ladder rows=0** (only game alternate_spreads/totals exist; no high-alt player rungs).
- Kalshi: quote_time_log rows=3116912, unique_tickers=69540, NCAAF rows=0, NCAAF ET dates=0; results.jsonl rows=31540, NCAAF tickers=0. **F3 Kalshi-mid gate FAIL / INCONCLUSIVE (<15 ET dates).**
- odds_hist.db read-only: {'tables': ['events', 'prop_lines', 'ledger', 'runs'], 'event_sports': {'americanfootball_nfl': 1010, 'basketball_nba': 3632, 'icehockey_nhl': 2633}, 'prop_lines_rows': 689912, 'prop_lines_sports': {'americanfootball_nfl': 144692, 'basketball_nba': 480392, 'icehockey_nhl': 64828}, 'ncaaf_events': 0}.
- fs_parlay_legs.parquet: {'sports': {'NBA': 779307, 'NCAAB': 68286, 'NHL': 20302, 'NFL': 82076}, 'ncaaf_rows': 0, 'translated_main_fair_rows': 631421, 'translated_main_fair_used': 0} (translated_main_fair rows are banned and used=0).
- Paid-feed snapshot: {'captured_at_pt': '2026-12-26T09:25:38.310232-08:00', 'sources': ['bball_index', 'cleaning_the_glass', 'evolving_hockey', 'kenpom', 'manifest_2026-12-26.json', 'pff'], 'pff_files': ['defense_coverage_summary.csv', 'manifest.json', 'offense_blocking.csv', 'pass_rush_summary.csv', 'passing_summary.csv', 'receiving_summary.csv'], 'ncaaf_cfb_files': [], 'used_as_pregame_feature': False, 'note': 'single 2026-12-26 09:25 PT capture; PFF snapshot is NFL-only; excluded for pre-capture games and no NCAAF file exists'}.
- Season coverage: present=[2026], missing_for_fixed_split=[2023, 2024, 2025]. F1=INCONCLUSIVE; F2=INCONCLUSIVE; F3=INCONCLUSIVE.

## 2. Fixed split status and within-2026 diagnostic scope
- F1/F2 multi-season walk-forward: **INCONCLUSIVE** (local NCAAF player stats are 2026-only; no 2023-24/2024-25/2025-26 seasons; prop prices only Dec 15-26 2026).
- F3 2026-27 YTD with frozen prior-season fit: **INCONCLUSIVE** (no 2025-26 local season to fit a frozen prior model; Kalshi NCAAF prop quotes cover 0 ET dates; no alt player ladders).
- Non-promotable within-2026 diagnostic (`WF_2026_within_season`): train = all pre-test player-games (expanding window by ET dates, Nov 28-29 excluded; training rows at first test date=2834), test = Dec 15-26 props with real-vig book closes (n=332 player-markets, 22 games, 9 ET dates).
- Exclusion flow: consensus player-markets=358 -> non-DNP=332 -> spread<=0.05=332 -> primary valid=332.

## 3. Right-tail accounting by rung family (main line only; no alt player ladders)
Local NCAAF props have **no alternate player ladders** (only main lines at half-point puts). The only available rung family is the normal main-line rung; derived high-line (line >= prior mean + 1 prior SD) cells are reported as non-alt subsets. Profit/staked dollars are one $1-payout contract per row, exact ceil fee on real YES ask. B1_market_close = mean real-vig no-vig consensus across two-sided books at the modal line.

| family | n | pg | games | ETdates | hit | mean mkt p | mean ask | hit-mkt | hit-ask | mean fee | ROI post-fee | profit $ | staked $ | emp skew | exceed ratio |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| pass_MAIN | 38 | 38 | 22 | 9 | 50.0% | 50.1% | 53.3% | -0.0009 | -0.0331 | 0.0200 | -9.6% | -2.02 | 21.02 | -0.330 | 0.998 |
| rush_MAIN | 110 | 110 | 22 | 9 | 46.4% | 50.0% | 53.2% | -0.0363 | -0.0682 | 0.0200 | -16.0% | -9.71 | 60.71 | 0.901 | 0.927 |
| rec_MAIN | 184 | 184 | 22 | 9 | 57.6% | 49.9% | 53.1% | +0.0767 | +0.0447 | 0.0200 | 4.5% | +4.54 | 101.46 | 0.997 | 1.154 |
| ALL_MAIN | 332 | 264 | 22 | 9 | 53.0% | 50.0% | 53.2% | +0.0304 | -0.0017 | 0.0200 | -3.9% | -7.19 | 183.19 | 2.017 | 1.061 |
| rec_HIGH_LINE_Z1 | 18 | 18 | 11 | 7 | 50.0% | 50.0% | 53.2% | -0.0004 | -0.0324 | 0.0200 | -9.5% | -0.94 | 9.94 | 1.642 | 0.999 |
| ALL_HIGH_LINE_Z1 | 24 | 24 | 15 | 9 | 54.2% | 50.1% | 53.3% | +0.0409 | +0.0088 | 0.0200 | -2.0% | -0.27 | 13.27 | 1.753 | 1.082 |

| family | Brier mkt | Brier model | dBrier [95% CI gid] | dLogLoss [95% CI gid] | rel slope model all/top | rel slope mkt all/top |
|---|---:|---:|---|---|---|---|
| pass_MAIN | 0.2493 | 0.3135 | +0.0642 [+0.0032, +0.1346] | +0.1621 [+0.0121, +0.3390] | -1.038/-8.460 | 41.461/28.103 |
| rush_MAIN | 0.2492 | 0.2907 | +0.0414 [+0.0025, +0.0830] | +0.0937 [+0.0087, +0.1806] | 0.037/0.999 | 11.640/10.546 |
| rec_MAIN | 0.2494 | 0.2745 | +0.0251 [+0.0006, +0.0503] | +0.0588 [+0.0037, +0.1169] | 0.461/0.484 | 13.595/17.969 |
| ALL_MAIN | 0.2494 | 0.2843 | +0.0350 [+0.0121, +0.0579] | +0.0822 [+0.0287, +0.1379] | 0.232/0.412 | 13.184/3.713 |
| rec_HIGH_LINE_Z1 | 0.2506 | 0.3135 | +0.0629 [-0.0870, +0.2109] | +0.1672 [-0.1689, +0.4892] | 1.189/806.116 | -69.489/50.080 |
| ALL_HIGH_LINE_Z1 | 0.2502 | 0.3542 | +0.1039 [-0.0211, +0.2222] | +0.2852 [-0.0052, +0.5789] | 0.418/13.638 | -29.828/-1.059 |

- Market-implied skew cannot be reconstructed: one main-line rung per player-market, no alternate ladder. Exceedance ratio = realized hit rate / mean market-implied main-line probability.

Derived high-line z>=0.5 descriptive cells (non-alt subset):
| family | n | hit | mean mkt p | hit-mkt | ROI post-fee | profit $ | dBrier | dLogLoss | emp skew | exceed ratio |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| pass_HIGHLINE_Z05 | 8 | 50.0% | 50.1% | -0.0006 | -9.6% | -0.42 | +0.1229 | 0.3873 | -1.202 | 0.999 |
| rush_HIGHLINE_Z05 | 17 | 52.9% | 50.1% | +0.0285 | -4.3% | -0.40 | +0.0583 | 0.1323 | 0.887 | 1.057 |
| rec_HIGHLINE_Z05 | 25 | 48.0% | 50.0% | -0.0200 | -13.0% | -1.80 | +0.0699 | 0.1846 | 1.487 | 0.960 |
| ALL_HIGHLINE_Z05 | 50 | 50.0% | 50.0% | -0.0004 | -9.5% | -2.63 | +0.0744 | 0.1992 | 1.502 | 0.999 |

### DNP / absent-player sensitivity (guardrail: exclude DNP scalar settlements)
| set | n | pg | games | dates | hit | mean mkt p | hit-mkt | ROI post-fee | profit $ | staked $ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| PRIMARY_EXCL_DNP | 332 | 264 | 22 | 9 | 53.0% | 50.0% | +0.0304 | -3.9% | -7.19 | 183.19 |
| SENSITIVITY_DNP_AS_ZERO | 358 | 290 | 22 | 9 | 49.2% | 50.0% | -0.0081 | -10.9% | -21.53 | 197.53 |
| DNP_ROWS_ONLY | 26 | 26 | 15 | 9 | 0.0% | 49.9% | -0.4992 | -100.0% | -14.34 | 14.34 |

### Line-vs-prior-mean and high-line cells (step 4)
| market | n | mean line | mean prior mean | mean line-prior | median | n z>=0.5 | hit z>=0.5 | mkt p z>=0.5 | n z>=1 | hit z>=1 | mkt p z>=1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| pass | 38 | 206.8 | 196.3 | 10.5 | 6.8 | 8 | 50.0% | 50.1% | 4 | 75.0% | 50.1% |
| rush | 110 | 43.8 | 47.9 | -4.3 | -2.5 | 17 | 52.9% | 50.1% | 2 | 50.0% | 50.3% |
| rec | 184 | 32.2 | 38.4 | -6.2 | -5.5 | 25 | 48.0% | 50.0% | 18 | 50.0% | 50.0% |
| ALL | 332 | 56.0 | 59.7 | -3.6 | -4.5 | 50 | 50.0% | 50.0% | 24 | 54.2% | 50.1% |

## 4. Within-2026 chronological diagnostic vs B1_market_close (non-promotable)
Model = strictly causal prior-only location-scale empirical-residual model (player prior mean/SD shrunk to train, empirical standardized residual survival from training dates); candidate features fit by univariate OLS on train residuals. Walk-forward by ET date; no market price enters the model. Negative dBrier/dLogLoss = model better than B1_market_close.

| family | n | hit | mean mkt p | mean model p | Brier mkt | Brier model | dBrier [CI gid] | dLogLoss [CI gid] | ROI post-fee all | rel model top |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| pass_MAIN | 38 | 50.0% | 50.1% | 35.8% | 0.2493 | 0.3135 | +0.0642 [+0.0032, +0.1346] | +0.1621 [+0.0121, +0.3390] | -9.6% | -8.460 |
| rush_MAIN | 110 | 46.4% | 50.0% | 37.5% | 0.2492 | 0.2907 | +0.0414 [+0.0025, +0.0830] | +0.0937 [+0.0087, +0.1806] | -16.0% | 0.999 |
| rec_MAIN | 184 | 57.6% | 49.9% | 40.5% | 0.2494 | 0.2745 | +0.0251 [+0.0006, +0.0503] | +0.0588 [+0.0037, +0.1169] | 4.5% | 0.484 |
| ALL_MAIN | 332 | 53.0% | 50.0% | 39.0% | 0.2494 | 0.2843 | +0.0350 [+0.0121, +0.0579] | +0.0822 [+0.0287, +0.1379] | -3.9% | 0.412 |

### Feature discovery: new candidate variables (strict walk-forward OOS, BH/Holm ledger)
Candidate state cell = theory-positive half of the test rows using the training median threshold (direction noted). Placebo = same market and ask-price bin, rows outside the target mask.

| cell | n | mean coef/SD | hit | mean mkt p | mean p model | dBrier [CI gid] | dLogLoss [CI gid] | q_BH | q_Holm | ROI all | placebo dBrier | placebo ROI |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|
| rush_x_oline_talent_gap | 65 | -2.830 | 49.2% | 50.0% | 37.2% | +0.0477 [+0.0047, +0.1014] | +0.1074 [+0.0089, +0.2387] | 1.000 | 1.000 | -10.8% | 0.0101 | -21.9% |
| rush_x_team_explosive15_prior | 58 | -1.450 | 53.4% | 50.0% | 37.5% | +0.0427 [-0.0045, +0.0969] | +0.0964 [-0.0081, +0.2145] | 1.000 | 1.000 | -3.2% | 0.0108 | -28.3% |
| rush_x_player_explosive15_prior | 110 | -0.306 | 46.4% | 50.0% | 37.3% | +0.0411 [+0.0024, +0.0827] | +0.0927 [+0.0077, +0.1789] | 1.000 | 1.000 | -16.0% | n/a | n/a |
| pass_x_qb_mobile_share_prior | 25 | 12.585 | 48.0% | 50.1% | 39.3% | +0.0446 [-0.0119, +0.0971] | +0.0993 [-0.0246, +0.2180] | 1.000 | 1.000 | -13.2% | 0.1776 | 30.0% |
| pass_x_opp_pressure_rate_prior | 26 | 4.581 | 57.7% | 50.1% | 36.9% | +0.0797 [+0.0067, +0.1607] | +0.1994 [+0.0169, +0.4130] | 1.000 | 1.000 | 4.2% | 0.1117 | -9.4% |
| pass_x_qb_mobile_x_pressure | 26 | 10.159 | 50.0% | 50.1% | 38.9% | +0.0413 [-0.0129, +0.0888] | +0.0927 [-0.0322, +0.2037] | 1.000 | 1.000 | -9.6% | 0.0595 | -23.6% |
| pass_x_pass_protection_prior | 21 | -1.632 | 47.6% | 50.0% | 38.3% | +0.0738 [-0.0150, +0.1709] | +0.1966 [-0.0334, +0.4557] | 1.000 | 1.000 | -13.9% | 0.0162 | -39.8% |
| rec_x_wr1_target_share_prior | 133 | 6.415 | 60.2% | 50.0% | 49.4% | +0.0239 [-0.0092, +0.0549] | +0.0618 [-0.0151, +0.1406] | 1.000 | 1.000 | 8.9% | 0.0096 | -5.8% |
| rec_x_opp_pass_weakness_prior | 89 | 0.175 | 53.9% | 50.0% | 38.3% | +0.0212 [-0.0169, +0.0603] | +0.0524 [-0.0420, +0.1470] | 1.000 | 1.000 | -2.3% | 0.0324 | 20.3% |
| rec_x_wr1_x_weak_cov | 133 | 5.244 | 57.1% | 50.0% | 45.1% | +0.0213 [-0.0045, +0.0456] | +0.0525 [-0.0074, +0.1164] | 1.000 | 1.000 | 3.5% | 0.0230 | 5.1% |
| rec_x_team_pass_exp20_prior | 97 | -0.419 | 61.9% | 49.9% | 43.6% | +0.0125 [-0.0199, +0.0503] | +0.0281 [-0.0431, +0.1184] | 1.000 | 1.000 | 12.3% | 0.0380 | 3.8% |

### High-line z>=1 cells (M_PRIOR vs B1_market_close; price-matched placebo)
| family | n | hit | mean mkt p | mean model p | dBrier [CI gid] | dLogLoss [CI gid] | q_BH | placebo dBrier | placebo ROI |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|
| rec_HIGH_LINE_Z1 | 18 | 50.0% | 50.0% | 21.6% | +0.0629 [-0.0870, +0.2109] | +0.1672 [-0.1689, +0.4892] | 1.000 | -0.0079 | 20.7% |
| ALL_HIGH_LINE_Z1 | 24 | 54.2% | 50.1% | 20.8% | +0.1039 [-0.0211, +0.2222] | +0.2852 [-0.0052, +0.5789] | 1.000 | 0.0445 | 20.7% |

## 5. Tail calibration (predicted vs realized P(stat >= rung))
- Pooled model reliability slope (all)=0.232; top-quartile slope=0.412 (n=83).
- Pooled market reliability slope (all)=13.184; top-quartile slope=3.713 (n=83).

| p bin | n model | mean pred model | hit model | n mkt | mean pred mkt | hit mkt |
|---|---:|---:|---:|---:|---:|---:|
| [0.00, 0.35) | 153 | 25.2% | 51.6% | n/a | n/a | n/a |
| [0.35, 0.45) | 84 | 39.8% | 51.2% | 2 | 42.3% | 0.0% |
| [0.45, 0.55) | 45 | 49.6% | 57.8% | 330 | 50.0% | 53.3% |
| [0.55, 0.65) | 21 | 58.7% | 47.6% | n/a | n/a | n/a |
| [0.65, 1.00) | 29 | 78.3% | 62.1% | n/a | n/a | n/a |

## 6. Feature mechanism readout & proposed new variables
- `oline_talent_gap`: team prior rush yards/carry minus opponent prior rush yards/carry allowed (box/PBP OL-DL talent-gap run proxy)
- `team_explosive15_prior`: team prior share of rush plays >=15 yards (PBP explosive-run history)
- `player_explosive15_prior`: player prior share of own PBP rush attempts >=15 yards
- `qb_mobile_share_prior`: player prior carry share (carries / team rush attempts) for pass props (mobile QB scrambling share)
- `opp_pressure_rate_prior`: opponent prior (sacks + QB hurries) / dropbacks from PBP (blitz/pressure proxy)
- `qb_mobile_x_pressure`: qb_mobile_share_prior * opp_pressure_rate_prior (mobile QB vs pressure)
- `pass_protection_prior`: team prior pressure rate allowed (sacks+hurries)/dropbacks
- `wr1_target_share_prior`: player prior target share (PBP named targets / team pass attempts)
- `opp_pass_weakness_prior`: opponent prior passing yards allowed per pass attempt (weak coverage proxy)
- `wr1_x_weak_cov`: wr1_target_share_prior * opp_pass_weakness_prior (WR1 vs weak coverage)
- `team_pass_exp20_prior`: team prior share of PBP pass attempts >=20 yards (explosive pass play history)

| feature | market | theory dir | mean coef/SD | median coef | coef min..max | fits |
|---|---|---|---:|---:|---|---:|
| oline_talent_gap | rush | 1 | -2.830 | -2.828 | -3.083..-2.669 | 9 |
| opp_pass_weakness_prior | rec | 1 | 0.175 | 0.176 | 0.133..0.201 | 9 |
| opp_pressure_rate_prior | pass | 1 | 4.581 | 4.645 | 3.690..5.426 | 9 |
| pass_protection_prior | pass | -1 | -1.632 | -1.753 | -1.917..-1.010 | 9 |
| player_explosive15_prior | rush | 1 | -0.306 | -0.299 | -0.430..-0.208 | 9 |
| qb_mobile_share_prior | pass | 1 | 12.585 | 12.639 | 12.111..13.100 | 9 |
| qb_mobile_x_pressure | pass | 1 | 10.159 | 10.295 | 9.630..10.593 | 9 |
| team_explosive15_prior | rush | 1 | -1.450 | -1.449 | -1.495..-1.409 | 9 |
| team_pass_exp20_prior | rec | 1 | -0.419 | -0.423 | -0.471..-0.379 | 9 |
| wr1_target_share_prior | rec | 1 | 6.415 | 6.430 | 6.187..6.571 | 9 |
| wr1_x_weak_cov | rec | 1 | 5.244 | 5.273 | 5.085..5.337 | 9 |

## 7. Multiplicity, F3 Kalshi and verdict
- Formal tests=34, BH q<=0.05=0, Holm q<=0.05=0; significant calibration cells=0; positive ROI cells gate=0; book-only BH signal cells=0.
- Kalshi-mid OOS gate: **INCONCLUSIVE / forward-shadow pending (0 NCAAF Kalshi ET dates < 15; no alt player ladders)**; prop ET dates=9, Kalshi NCAAF rows=None.
- Maker diagnostic: {'ok': True, 'shadow_rows': 9989, 'sports': {'NBA': 5536, 'NCAAB': 3889, 'NHL': 564}, 'ncaaf_rows': 0, 'maker_roi_claim': False, 'note': 'shadow_sim has no football/NCAAF rows; fill-conditional maker sim not applicable to NCAAF; no maker ROI claim'}.
- Why it is INCONCLUSIVE: Coverage is insufficient for the fixed gate: NCAAF player stats are 2026-only (Oct 27-Dec 26) so F1/F2 seasons are absent; there is no 2025-26 season for a frozen prior-season F3 fit; NCAAF props exist only Dec 15-26 2026 as main lines (9 ET dates, 358 two-sided player-markets, 0 alternate player ladders); quote_time_log/results.jsonl contain 0 NCAAF rows so the Kalshi-mid OOS gate is INCONCLUSIVE. Within-2026 book-close diagnostics show no BH-significant improvement over B1_market_close and negative taker ROI after vig+fee; strongest bias is DNP exclusion (absent box-score players have hit=0).
- Next hypothesis: Build a multi-season NCAAF player-game + PBP + closing-prop dataset (2023-26) with player_id crosswalk, participation/DNP flags and alternate-player ladders; then test OL/DL talent-gap x explosive-run and mobile-QB x pressure cells in the fixed F1/F2/F3 split.

## 8. Ingest specification for a future multi-season NCAAF study
- Required: Players/game stats for 2023-24, 2024-25, 2025-26, 2026-27: season, event_id, ET slate_date, team_id, opponent_id, player_id, display_name, position, pass_yds, pass_att, pass_comp, pass_tds, rush_yds, carries, rec_yds, receptions, targets, fumbles, injury/participation flag.
- Required: Play-by-play for the same seasons: event_id, drive_id, play_id, offense_team_id, defense_team_id, play_type, stat_yardage, rusher_id, passer_id, target_receiver_id, sack/hurry/pressure flags, penalty flags.
- Required: Team box scores per game: event_id, team_id, opponent_id, score, total_yards, net_passing_yards, completion_attempts, rushing_yards, rushing_attempts, turnovers, plays, kickoff_utc, neutral/indoor, pregame weather.
- Required: Closing player prop odds for every season: snapshot_ts_utc, event_id, bookmaker, market (pass/rush/reception yds and any alt ladders), player_id/name, line, over_price, under_price; require two-sided real-vig quotes at the same point or documented no-vig consensus method.
- Required: Kalshi NCAAF prop quotes (if offered): ticker, series, game_start_utc, ET game_date, yes_bid, yes_ask, spread, settlement, mapped to player_id and line; require 15+ ET dates before any Kalshi-mid OOS gate.
- Required: Crosswalk: odds-API player name <-> ESPN player_id <-> team_id per event, with DNP/participation status and bowl opt-out flags.
- Split F1: train seasons 2023-24 only -> test 2024-25, no gid overlap
- Split F2: train 2023-24 + 2024-25 -> test 2025-26, no gid overlap
- Split F3: 2026-27 YTD scored with a frozen prior-season (2025-26) model fit; require 15+ ET dates of Kalshi prop quotes joined to settled results
- Split exclusions: exclude Nov 28-29 from fitting and scoring; lag all same-game box/PBP stats to strictly prior kickoff; convert all UTC timestamps to America/New_York ET slate_date
- Gate: No translated_main_fair rows; real-vig two-sided consensus_main or real Kalshi asks only; spread <= 0.05-0.06
- Gate: Exact ceil taker fee ceil(7*p*(1-p))/100; DNP scalar settlements excluded or explicitly flagged
- Gate: Game- and ET-date-clustered bootstrap CIs; BH and Holm q<=0.05 across every formal cell
- Gate: Beat BOTH B1_market_close and Kalshi mid OOS on Brier/log-loss and show fee-adjusted taker ROI > 0 with >=50 bets for EDGE
- Current blocker: NCAAF player stats are 2026-only (Oct 27-Dec 26; 313 events; 36 dates); no 2023-24/2024-25/2025-26 seasons
- Current blocker: NCAAF prop closing odds are Dec 15-26 2026 only (22 events, 9 ET dates, 358 two-sided player-markets, 6 books); no alternate player ladders (only main lines)
- Current blocker: quote_time_log and results.jsonl have zero NCAAF/CFB rows; Kalshi NCAAF prop gate has 0 ET dates (<15)
- Current blocker: PFF paid snapshot is NFL-only and single-capture; no NCAAF paid feed; no participation/snap data to separate DNP from zero-stat games

## 9. Guardrails summary
- No git commit/push; no secrets; no database writes (odds_hist.db opened ?mode=ro only); no live models/recorders/port 8787 touched.
- CoS-064 G1: translated_main_fair used=0; real-vig two-sided consensus at modal line; spread<=0.05; exact ceil taker fee ceil(7*p*(1-p))/100; DNP scalar settlements excluded (sensitivity includes them as zero).
- CoS-064 G2: all UTC timestamps converted to America/New_York ET slate_date; prop ET dates=9 (<15) so F3 Kalshi gate INCONCLUSIVE.
- CoS-064 G3: maker diagnostic run against fbq404_work/shadow_sim.parquet; no NCAAF rows; no maker-ROI claim.
- Paid-feed lookahead ban: PFF snapshot is NFL-only, single capture 2026-12-26 09:25 PT; never used as a pregame feature.
- No SGP/RFQ smearing, no naive product SGP baseline, no soft retail triggers; research only, no bets/orders/APIs.
- FBQ-667 hygiene: raw OOS prediction panel deleted after non-EDGE/INCONCLUSIVE verdict; intermediate work files removed.
- No-overwrite guard: target report/json absent and untracked; safe_out checked before write.

## 10. Artifacts
- Script: `research/freebuff_runs/fbq832_rt_ncaaf_high_alt_rush_rec_pass_ceiling_breakout_yes.py`
- Metrics JSON: `research/freebuff_runs/fbq832_rt_ncaaf_high_alt_rush_rec_pass_ceiling_breakout_yes.json`
- Report: `research/freebuff_runs/fbq832_rt_ncaaf_high_alt_rush_rec_pass_ceiling_breakout_yes.md`
- OOS prediction panel: written during run then deleted per FBQ-667 hygiene (non-EDGE/INCONCLUSIVE verdict); no raw prediction CSV/parquet retained
