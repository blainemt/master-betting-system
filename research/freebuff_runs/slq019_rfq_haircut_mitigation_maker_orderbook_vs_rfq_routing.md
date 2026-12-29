# SLQ-019 — End-to-End Multi-Leg Execution Router: Dynamic RFQ Fill/Fair Floor vs Decomposed Single-Market Orderbook vs Abstain

**Verdict: NO EDGE**  
**Generated:** 2026-12-23  
**Research only.** No SQLite opened. `data/real_kalshi_combos.jsonl` read-only. No bets, RFQs, or git push. Nov 28-29 excluded from all training and test metrics.

## 1. Strongest counterargument first

No static execution router can create positive EV out of a negative-EV leg model, and strict RFQ fill/fair floors or decomposed singles may collapse fill volume (selection bias toward adverse-selected quotes) or incur double spread + taker fees worse than the RFQ haircut.

Confirmed in part and reversed in part: RFQ fills show a severe win-rate shortfall vs fair (1 realized win(s) vs 8.09 fair-expected wins across 116 settled tickets) and median all-in H=0.628 (median drag 59.1c per $1); decomposed parallel singles have much smaller drag (3.9c at 0.6-0.8 price band) on real asks but still lose post-fee (-3.7% forward ROI); K-leg rollover compounds fees to catastrophic drag for large K. Neither mode has positive post-fee ROI, and no router beats ALWAYS_SINGLES_TAKER on drag after multiplicity correction.

## 2. Inputs and data summary

| Input | Rows used | Days | Range | Notes |
|---|---:|---:|---|---|
| RFQ fills (`fbq005_fills.csv` superset from `real_kalshi_combos.jsonl`, joined with `rfq_fills.csv`) | 181 | 21 | 2026-10-21..2026-12-16 | 115 games; 116 settled (1 win); TOO_SHORT=False |
| Forward real-ask legs | 59095 | 45 | 2026-10-28..2026-12-16 | 1922 gids; ask==fair 99.1% |
| Historical NBA legs | 779307 | — | 2023-10-24..2026-04-12 | seasons 2023-24, 2024-25, 2025-26; only NBA hit informative |
| Combos leg quotes (spread) | 7104 ask/bid pairs | — | — | median spread 2.0c, mean 5.1c |

Walk-forward OOS RFQ panel: {"n": 165, "n_days": 18, "date_min": "2026-10-30", "date_max": "2026-12-16", "n_games": 100, "TOO_SHORT": false}

## 3. Execution drag audit across modes (Nov 28-29 excluded)

### 3.1 RFQ combo (empirical `fill / fair` haircut; all-in includes actual fill fees)

Overall n=181, days=21 (2026-10-21..2026-12-16), median H_allin=0.628, mean H_allin=0.638, median H_prefee=0.672, mean drag=150.7c per $1 (median 59.1c), fee drag median=6.49c.

**By K_bin**

| Cell | n | days | range | median H_allin | mean H_allin | mean drag c/$1 | settled n | wins | exp wins (Σp_fair) | win_rate | TOO_SHORT |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| <=10 | 18 | 9 | 2026-10-21..2026-12-16 | 0.931 | 1.050 | 8.0 | 11 | 1 | 3.41 | 0.091 | True |
| 11-20 | 34 | 12 | 2026-10-28..2026-12-16 | 0.715 | 0.740 | 45.9 | 22 | 0 | 0.90 | 0.000 | True |
| 21-30 | 37 | 11 | 2026-10-29..2026-12-16 | 0.587 | 0.601 | 156.3 | 22 | 0 | 0.38 | 0.000 | True |
| 31-50 | 58 | 13 | 2026-10-28..2026-12-16 | 0.595 | 0.570 | 181.4 | 41 | 0 | 1.70 | 0.000 | True |
| 51+ | 34 | 11 | 2026-10-29..2026-12-16 | 0.484 | 0.476 | 272.6 | 20 | 0 | 1.70 | 0.000 | True |

**By sport**

| Cell | n | days | range | median H_allin | mean H_allin | mean drag c/$1 | settled n | wins | exp wins (Σp_fair) | win_rate | TOO_SHORT |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| nba | 85 | 14 | 2026-10-21..2026-12-16 | 0.723 | 0.726 | 100.9 | 54 | 1 | 2.97 | 0.019 | False |
| ncaab | 17 | 4 | 2026-12-03..2026-12-09 | 0.928 | 0.847 | 26.6 | 17 | 0 | 1.29 | 0.000 | True |
| nfl | 4 | 2 | 2026-11-21..2026-11-26 | 0.981 | 0.976 | 2.5 | 1 | 0 | 0.34 | 0.000 | True |
| nhl | 73 | 10 | 2026-10-29..2026-12-16 | 0.457 | 0.463 | 249.4 | 42 | 0 | 3.14 | 0.000 | True |
| unknown | 2 | 1 | 2026-11-30..2026-11-30 | 0.862 | 0.862 | 17.6 | 2 | 0 | 0.35 | 0.000 | True |

**By conc_bin**

| Cell | n | days | range | median H_allin | mean H_allin | mean drag c/$1 | settled n | wins | exp wins (Σp_fair) | win_rate | TOO_SHORT |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 9 | 6 | 2026-10-21..2026-12-09 | 0.966 | 0.996 | 5.7 | 5 | 0 | 1.53 | 0.000 | True |
| 2 | 35 | 11 | 2026-10-29..2026-12-16 | 0.784 | 0.798 | 32.3 | 30 | 1 | 2.17 | 0.033 | True |
| 3 | 42 | 15 | 2026-10-21..2026-12-16 | 0.614 | 0.715 | 79.3 | 29 | 0 | 0.50 | 0.000 | False |
| 4-5 | 42 | 11 | 2026-10-29..2026-12-16 | 0.698 | 0.664 | 118.8 | 24 | 0 | 1.28 | 0.000 | True |
| 6+ | 53 | 11 | 2026-10-28..2026-12-16 | 0.365 | 0.391 | 335.5 | 28 | 0 | 2.61 | 0.000 | True |

**By pband**

| Cell | n | days | range | median H_allin | mean H_allin | mean drag c/$1 | settled n | wins | exp wins (Σp_fair) | win_rate | TOO_SHORT |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| <=0.005 | 41 | 12 | 2026-10-21..2026-12-16 | 0.665 | 0.751 | 58.6 | 31 | 0 | 0.09 | 0.000 | True |
| 0.005-0.02 | 64 | 16 | 2026-10-21..2026-12-16 | 0.628 | 0.616 | 131.9 | 46 | 0 | 0.57 | 0.000 | False |
| 0.02-0.05 | 21 | 11 | 2026-10-28..2026-12-16 | 0.530 | 0.491 | 327.2 | 11 | 0 | 0.32 | 0.000 | True |
| >0.05 | 55 | 18 | 2026-10-21..2026-12-16 | 0.744 | 0.636 | 173.9 | 28 | 1 | 7.12 | 0.036 | False |

**By Hpref_bin**

| Cell | n | days | range | median H_allin | mean H_allin | mean drag c/$1 | settled n | wins | exp wins (Σp_fair) | win_rate | TOO_SHORT |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| <=0.5 | 51 | 12 | 2026-10-28..2026-12-16 | 0.262 | 0.256 | 439.5 | 29 | 0 | 2.88 | 0.000 | True |
| 0.5-0.65 | 33 | 11 | 2026-10-21..2026-12-16 | 0.541 | 0.541 | 85.7 | 26 | 0 | 0.30 | 0.000 | True |
| 0.65-0.8 | 30 | 9 | 2026-10-29..2026-12-16 | 0.669 | 0.671 | 49.6 | 24 | 0 | 0.34 | 0.000 | True |
| 0.8-1.0 | 39 | 15 | 2026-10-21..2026-12-16 | 0.854 | 0.853 | 17.7 | 20 | 0 | 1.05 | 0.000 | False |
| >1.0 | 28 | 16 | 2026-10-21..2026-12-16 | 0.988 | 1.114 | -5.1 | 17 | 1 | 3.51 | 0.059 | False |

### 3.2 Decomposed single-market orderbook (real Kalshi ask, taker fee `ceil(0.07*p*(1-p)*100)/100`)

Forward real-ask legs: n=59095, days=45 (2026-10-28..2026-12-16), mean ask=0.773, mean hit=0.759, mean taker fee=1.50c, realized ROI=-3.66%, H_leg=0.963, drag=3.8c per $1, hit-ask=-1.38c.

| Sport | n | days | mean ask | mean hit | fee c | realized ROI | H_leg | drag c/$1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | 7230 | 13 | 0.834 | 0.821 | 1.42 | -3.17% | 0.968 | 3.3 |
| NCAAB | 51051 | 43 | 0.763 | 0.749 | 1.52 | -3.76% | 0.962 | 3.9 |
| NHL | 814 | 20 | 0.835 | 0.828 | 1.33 | -2.41% | 0.976 | 2.5 |

| Ask band | n | days | mean ask | mean hit | fee c | realized ROI | H_leg | drag c/$1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0-0.2 | 107 | 30 | 0.144 | 0.056 | 1.26 | -64.20% | 0.358 | 179.3 |
| 0.2-0.4 | 1696 | 42 | 0.328 | 0.313 | 2.00 | -10.16% | 0.898 | 11.3 |
| 0.4-0.6 | 9125 | 43 | 0.511 | 0.508 | 2.00 | -4.48% | 0.955 | 4.7 |
| 0.6-0.8 | 16866 | 45 | 0.703 | 0.696 | 2.00 | -3.75% | 0.962 | 3.9 |
| 0.8-0.9 | 13381 | 44 | 0.855 | 0.837 | 1.22 | -3.45% | 0.966 | 3.6 |
| 0.9-1.0 | 17920 | 44 | 0.955 | 0.934 | 0.95 | -3.24% | 0.968 | 3.3 |

**Parallel singles vs K-leg rollover drag (from forward price-band H_leg):**

| K | price band | H_parallel | parallel drag c/$1 | H_rollover | rollover drag c/$1 |
|---:|---|---:|---:|---:|---:|
| 2 | 0-0.2 | 0.358 | 179.3 | 0.1282 | 680.3 |
| 2 | 0.2-0.4 | 0.898 | 11.3 | 0.8072 | 23.9 |
| 2 | 0.4-0.6 | 0.955 | 4.7 | 0.9125 | 9.6 |
| 2 | 0.6-0.8 | 0.962 | 3.9 | 0.9263 | 8.0 |
| 2 | 0.8-0.9 | 0.966 | 3.6 | 0.9322 | 7.3 |
| 2 | 0.9-1.0 | 0.968 | 3.3 | 0.9362 | 6.8 |
| 4 | 0-0.2 | 0.358 | 179.3 | 0.0164 | 5988.2 |
| 4 | 0.2-0.4 | 0.898 | 11.3 | 0.6515 | 53.5 |
| 4 | 0.4-0.6 | 0.955 | 4.7 | 0.8326 | 20.1 |
| 4 | 0.6-0.8 | 0.962 | 3.9 | 0.8581 | 16.5 |
| 4 | 0.8-0.9 | 0.966 | 3.6 | 0.8691 | 15.1 |
| 4 | 0.9-1.0 | 0.968 | 3.3 | 0.8765 | 14.1 |
| 10 | 0-0.2 | 0.358 | 179.3 | 0.0000 | 100000.0 |
| 10 | 0.2-0.4 | 0.898 | 11.3 | 0.3426 | 191.9 |
| 10 | 0.4-0.6 | 0.955 | 4.7 | 0.6326 | 58.1 |
| 10 | 0.6-0.8 | 0.962 | 3.9 | 0.6821 | 46.6 |
| 10 | 0.8-0.9 | 0.966 | 3.6 | 0.7041 | 42.0 |
| 10 | 0.9-1.0 | 0.968 | 3.3 | 0.7193 | 39.0 |
| 20 | 0-0.2 | 0.358 | 179.3 | 0.0000 | 100000.0 |
| 20 | 0.2-0.4 | 0.898 | 11.3 | 0.1174 | 752.0 |
| 20 | 0.4-0.6 | 0.955 | 4.7 | 0.4002 | 149.9 |
| 20 | 0.6-0.8 | 0.962 | 3.9 | 0.4653 | 114.9 |
| 20 | 0.8-0.9 | 0.966 | 3.6 | 0.4958 | 101.7 |
| 20 | 0.9-1.0 | 0.968 | 3.3 | 0.5174 | 93.3 |
| 30 | 0-0.2 | 0.358 | 179.3 | 0.0000 | 100000.0 |
| 30 | 0.2-0.4 | 0.898 | 11.3 | 0.0402 | 2387.0 |
| 30 | 0.4-0.6 | 0.955 | 4.7 | 0.2531 | 295.0 |
| 30 | 0.6-0.8 | 0.962 | 3.9 | 0.3174 | 215.1 |
| 30 | 0.8-0.9 | 0.966 | 3.6 | 0.3491 | 186.5 |
| 30 | 0.9-1.0 | 0.968 | 3.3 | 0.3722 | 168.7 |
| 50 | 0-0.2 | 0.358 | 179.3 | 0.0000 | 100000.0 |
| 50 | 0.2-0.4 | 0.898 | 11.3 | 0.0047 | 21089.3 |
| 50 | 0.4-0.6 | 0.955 | 4.7 | 0.1013 | 887.2 |
| 50 | 0.6-0.8 | 0.962 | 3.9 | 0.1477 | 577.1 |
| 50 | 0.8-0.9 | 0.966 | 3.6 | 0.1731 | 477.8 |
| 50 | 0.9-1.0 | 0.968 | 3.3 | 0.1926 | 419.2 |

Parallel singles drag is K-independent (average per-leg ROI); rollover compounds the per-leg haircut and becomes catastrophic for K>=10 (rollover drag capped at 100,000c per $1 for display).

### 3.3 Maker mode proxy (fee + spread + adverse-selection tax from FBQ-217/FBQ-252)

| Sport | n legs | mean ask | bid proxy | spread c | maker fee c | AS tax c | H_maker_leg | maker parallel drag c/$1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| nba | 7230 | 0.834 | 0.814 | 2.0 | 1.00 | 2.20 | 0.986 | 1.4 |
| nhl | 814 | 0.835 | 0.815 | 2.0 | 1.00 | 1.19 | 0.998 | 0.2 |
| ncaab | 51051 | 0.763 | 0.743 | 2.0 | 1.00 | 1.00 | 1.000 | 0.0 |

Passive maker fill probability is far below 1 (FBQ-252: 14-32%), and FBQ-217/FBQ-252 show net adverse-selection markouts are negative for NBA/NHL/NFL; maker mode does not certify an edge. NCAAB has no FBQ adverse-selection estimate (half-spread placeholder used), so its maker drag is a lower bound only.

## 4. Walk-forward RFQ haircut model and single cost model

RFQ model: {"n": 165, "n_days": 18, "date_min": "2026-10-30", "date_max": "2026-12-16", "oos_mae_logH": 0.4545877770099468, "spearman_H_hat_vs_real": 0.49574423783592275, "mean_drag_real_cents": 148.47152052692758, "mean_drag_hat_cents": 111.36766531014962}

- Train: expanding chronological window, dates < test date, min_train_rows=15.
- OOS dates: 18 (2026-10-30, 2026-11-20, 2026-11-21, 2026-11-22, 2026-11-25, 2026-11-26, 2026-11-27, 2026-11-30, 2026-12-01, 2026-12-02, 2026-12-03, 2026-12-04, 2026-12-08, 2026-12-09, 2026-12-10, 2026-12-11, 2026-12-12, 2026-12-16)
- Features: logK, logconc, logp, sport_nhl, sport_ncaab, sport_nfl, sport_unknown, hour_morning, hour_midday, hour_afternoon
- Single cost model: walk-forward per-leg H by sport + implied-leg-ask band from forward legs dated < d.

## 5. Router policy results (OOS, realized drag and ROI)

Drag is cents per $1 of fair value: RFQ uses empirical all-in `1/H_allin - 1`; singles use OOS calibration `1/H_leg - 1`. ROI proxy is fair-calibrated (`H_allin - 1` for RFQ, `H_leg - 1` for parallel singles, `H_leg^K - 1` for rollover); settled realized RFQ ROI `Σpnl/Σstake` is reported in the JSON and the adverse-selection section (ALWAYS_RFQ settled realized ROI = -0.8215).

| Policy | n routed | fill rate | days | range | %RFQ | %single | mean drag c/$1 [95% CI] | median drag | ROI proxy | settled RFQ n | wins | exp wins | win-p_fair | TOO_SHORT |
|---|---:|---:|---:|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---|
| ALWAYS_RFQ | 165 | 1.000 | 18 | 2026-10-30..2026-12-16 | 1.00 | 0.00 | 148.5 [87.6, 215.9] | 59.1 | -0.3649 | 116 | 1 | 8.09 | -0.876 | False |
| ALWAYS_SINGLES_TAKER | 165 | 1.000 | 18 | 2026-10-30..2026-12-16 | 0.00 | 1.00 | 3.3 [2.3, 4.3] | 3.3 | -0.0313 | 0 | 0 | 0.00 | n/a | False |
| RFQ_FLOOR_0.72 | 39 | 0.236 | 13 | 2026-10-30..2026-12-16 | 1.00 | 0.00 | 25.8 [6.1, 42.7] | 13.9 | -0.1208 | 30 | 1 | 3.94 | -0.746 | True |
| RFQ_FLOOR_0.78 | 31 | 0.188 | 10 | 2026-10-30..2026-12-16 | 1.00 | 0.00 | 24.1 [-1.6, 42.0] | 13.9 | -0.1018 | 27 | 1 | 3.58 | -0.721 | True |
| RFQ_FLOOR_0.82 | 27 | 0.164 | 8 | 2026-10-30..2026-12-09 | 1.00 | 0.00 | 27.5 [-3.3, 45.4] | 16.3 | -0.1170 | 23 | 1 | 3.48 | -0.713 | True |
| RFQ_FLOOR_0.86 | 22 | 0.133 | 8 | 2026-10-30..2026-12-09 | 1.00 | 0.00 | 25.5 [-11.6, 43.8] | 15.1 | -0.0894 | 21 | 1 | 3.47 | -0.711 | True |
| RFQ_FLOOR_0.9 | 22 | 0.133 | 8 | 2026-10-30..2026-12-09 | 1.00 | 0.00 | 25.5 [-11.6, 43.8] | 15.1 | -0.0894 | 21 | 1 | 3.47 | -0.711 | True |
| DYNAMIC_ROUTER_cap4c | 119 | 0.721 | 15 | 2026-10-30..2026-12-16 | 0.12 | 0.88 | 4.5 [1.9, 8.7] | 2.0 | -0.0352 | 13 | 1 | 2.12 | -0.528 | False |
| DYNAMIC_ROUTER_cap6c | 146 | 0.885 | 18 | 2026-10-30..2026-12-16 | 0.10 | 0.90 | 4.5 [2.4, 7.8] | 3.1 | -0.0367 | 13 | 1 | 2.12 | -0.528 | False |
| DYNAMIC_ROUTER_cap8c | 146 | 0.885 | 18 | 2026-10-30..2026-12-16 | 0.10 | 0.90 | 4.5 [2.4, 7.8] | 3.1 | -0.0367 | 13 | 1 | 2.12 | -0.528 | False |
| DYNAMIC_ROUTER_cap12c | 165 | 1.000 | 18 | 2026-10-30..2026-12-16 | 0.08 | 0.92 | 4.9 [2.8, 7.8] | 3.3 | -0.0413 | 13 | 1 | 2.12 | -0.528 | False |
| DYNAMIC_ROUTER_cap18c | 165 | 1.000 | 18 | 2026-10-30..2026-12-16 | 0.08 | 0.92 | 4.9 [2.8, 7.8] | 3.3 | -0.0413 | 13 | 1 | 2.12 | -0.528 | False |
| DYNAMIC_ROLLOVER_cap4c | 17 | 0.103 | 7 | 2026-10-30..2026-12-09 | 1.00 | 0.00 | 26.6 [-0.6, 40.6] | 16.3 | -0.1774 | 16 | 1 | 2.14 | -0.532 | True |
| DYNAMIC_ROLLOVER_cap6c | 19 | 0.115 | 7 | 2026-10-30..2026-12-09 | 1.00 | 0.00 | 24.0 [-0.6, 37.8] | 13.9 | -0.1605 | 18 | 1 | 3.46 | -0.711 | True |
| DYNAMIC_ROLLOVER_cap8c | 21 | 0.127 | 8 | 2026-10-30..2026-12-09 | 0.95 | 0.05 | 18.9 [-18.3, 34.7] | 11.5 | -0.0530 | 19 | 1 | 3.46 | -0.711 | True |
| DYNAMIC_ROLLOVER_cap12c | 26 | 0.158 | 8 | 2026-10-30..2026-12-09 | 0.81 | 0.19 | 19.5 [-8.2, 32.1] | 10.3 | -0.0723 | 20 | 1 | 3.46 | -0.711 | True |
| DYNAMIC_ROLLOVER_cap18c | 35 | 0.212 | 11 | 2026-10-30..2026-12-16 | 0.60 | 0.40 | 18.5 [0.2, 28.8] | 14.5 | -0.0888 | 20 | 1 | 3.46 | -0.711 | True |

## 6. Fill-rate vs cents-saved Pareto curve (vs ALWAYS_RFQ)

| Policy | fill rate | n routed | mean drag c/$1 | cents saved vs ALWAYS_RFQ | ROI proxy | settled RFQ win-p_fair |
|---|---:|---:|---:|---:|---:|---:|
| ALWAYS_RFQ | 1.000 | 165 | 148.5 | 0.0 | -0.3649 | -0.876 |
| ALWAYS_SINGLES_TAKER | 1.000 | 165 | 3.3 | 145.2 | -0.0313 | n/a |
| RFQ_FLOOR_0.72 | 0.236 | 39 | 25.8 | 122.7 | -0.1208 | -0.746 |
| RFQ_FLOOR_0.78 | 0.188 | 31 | 24.1 | 124.4 | -0.1018 | -0.721 |
| RFQ_FLOOR_0.82 | 0.164 | 27 | 27.5 | 121.0 | -0.1170 | -0.713 |
| RFQ_FLOOR_0.86 | 0.133 | 22 | 25.5 | 123.0 | -0.0894 | -0.711 |
| RFQ_FLOOR_0.9 | 0.133 | 22 | 25.5 | 123.0 | -0.0894 | -0.711 |
| DYNAMIC_ROUTER_cap4c | 0.721 | 119 | 4.5 | 144.0 | -0.0352 | -0.528 |
| DYNAMIC_ROUTER_cap6c | 0.885 | 146 | 4.5 | 144.0 | -0.0367 | -0.528 |
| DYNAMIC_ROUTER_cap8c | 0.885 | 146 | 4.5 | 144.0 | -0.0367 | -0.528 |
| DYNAMIC_ROUTER_cap12c | 1.000 | 165 | 4.9 | 143.5 | -0.0413 | -0.528 |
| DYNAMIC_ROUTER_cap18c | 1.000 | 165 | 4.9 | 143.5 | -0.0413 | -0.528 |
| DYNAMIC_ROLLOVER_cap4c | 0.103 | 17 | 26.6 | 121.8 | -0.1774 | -0.532 |
| DYNAMIC_ROLLOVER_cap6c | 0.115 | 19 | 24.0 | 124.5 | -0.1605 | -0.711 |
| DYNAMIC_ROLLOVER_cap8c | 0.127 | 21 | 18.9 | 129.6 | -0.0530 | -0.711 |
| DYNAMIC_ROLLOVER_cap12c | 0.158 | 26 | 19.5 | 129.0 | -0.0723 | -0.711 |
| DYNAMIC_ROLLOVER_cap18c | 0.212 | 35 | 18.5 | 129.9 | -0.0888 | -0.711 |

## 7. Adverse-selection & quote-toxicity check

p_fair_joint = fill_price / H_prefee (probability implied by the RFQ fair value at fill). High fill/fair quotes are toxic if realized win rate is below p_fair by more than low fill/fair quotes.

**Overall settled RFQ tickets:** n=116, days=12 (2026-11-25..2026-12-16), realized wins=1 (win rate 0.0086) vs fair-expected wins Σp_fair=8.09 (rate 0.0697); per-ticket excess=-0.0611, relative deficit=-0.876. Bootstrap 95% CI for per-ticket excess: [-0.1342, -0.0285], one-sided p(excess<0)=1.000.

**By fill/fair (`H_prefee`) bin:**

| H_prefee bin | settled n | days | wins | win rate | Σp_fair | expected rate | win-p_fair | deficit | TOO_SHORT |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| <=0.5 | 29 | 7 | 0 | 0.000 | 2.88 | 0.099 | -0.0992 | -1.000 | True |
| 0.5-0.65 | 26 | 6 | 0 | 0.000 | 0.30 | 0.012 | -0.0117 | -1.000 | True |
| 0.65-0.8 | 24 | 7 | 0 | 0.000 | 0.34 | 0.014 | -0.0143 | -1.000 | True |
| 0.8-1.0 | 20 | 8 | 0 | 0.000 | 1.05 | 0.053 | -0.0527 | -1.000 | True |
| >1.0 | 17 | 9 | 1 | 0.059 | 3.51 | 0.207 | -0.1478 | -0.715 | True |

**By all-in H floor (tickets that would pass a floor):**

| H_allin floor | settled n | days | wins | win rate | expected rate | win-p_fair | deficit | TOO_SHORT |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| >=0.72 | 40 | 11 | 1 | 0.025 | 0.117 | -0.0925 | -0.787 | True |
| >=0.78 | 35 | 11 | 1 | 0.029 | 0.130 | -0.1013 | -0.780 | True |
| >=0.82 | 33 | 11 | 1 | 0.030 | 0.134 | -0.1042 | -0.775 | True |
| >=0.86 | 28 | 11 | 1 | 0.036 | 0.150 | -0.1147 | -0.763 | True |
| >=0.9 | 23 | 11 | 1 | 0.043 | 0.180 | -0.1365 | -0.758 | True |

High-H minus low-H deficit difference 95% CI: [-0.2180, 0.0611], p(<0)=0.865. High fill/fair quotes do not show a better win rate relative to fair; this is the quote-toxicity failure mode.

## 8. Multiplicity correction (entire grid)

- Family size: 30 tests (10 non-baseline router policies x 2 baselines (ALWAYS_RFQ, ALWAYS_SINGLES_TAKER))

- Best raw one-sided p: 0.0000
- BH minimum q: 0.0000; BH survivors at 0.05: 15
- Holm survivors at 0.05: 15 (best Holm threshold 0.00167)

| Policy | Baseline | Mean drag improvement c/$1 | 95% CI | p one-sided | BH q | Holm reject |
|---|---|---:|---|---:|---:|---|
| RFQ_FLOOR_0.72 | ALWAYS_RFQ | 124.1 | [62.9, 193.0] | 0.0000 | 0.0000 | True |
| RFQ_FLOOR_0.72 | ALWAYS_SINGLES_TAKER | -21.4 | [-39.8, -2.3] | 0.9890 | 0.9890 | False |
| RFQ_FLOOR_0.78 | ALWAYS_RFQ | 127.4 | [61.7, 206.1] | 0.0000 | 0.0000 | True |
| RFQ_FLOOR_0.78 | ALWAYS_SINGLES_TAKER | -18.1 | [-39.1, 5.5] | 0.9370 | 0.9890 | False |
| RFQ_FLOOR_0.82 | ALWAYS_RFQ | 124.5 | [57.7, 205.3] | 0.0000 | 0.0000 | True |
| RFQ_FLOOR_0.82 | ALWAYS_SINGLES_TAKER | -21.0 | [-42.8, 7.2] | 0.9340 | 0.9890 | False |
| RFQ_FLOOR_0.86 | ALWAYS_RFQ | 127.4 | [56.9, 209.3] | 0.0000 | 0.0000 | True |
| RFQ_FLOOR_0.86 | ALWAYS_SINGLES_TAKER | -18.1 | [-41.1, 15.4] | 0.8770 | 0.9890 | False |
| RFQ_FLOOR_0.9 | ALWAYS_RFQ | 127.4 | [56.9, 209.3] | 0.0000 | 0.0000 | True |
| RFQ_FLOOR_0.9 | ALWAYS_SINGLES_TAKER | -18.1 | [-41.1, 15.4] | 0.8770 | 0.9890 | False |
| DYNAMIC_ROUTER_cap4c | ALWAYS_RFQ | 144.3 | [81.8, 210.5] | 0.0000 | 0.0000 | True |
| DYNAMIC_ROUTER_cap4c | ALWAYS_SINGLES_TAKER | -1.2 | [-5.5, 1.7] | 0.7020 | 0.9890 | False |
| DYNAMIC_ROUTER_cap6c | ALWAYS_RFQ | 144.3 | [81.9, 210.9] | 0.0000 | 0.0000 | True |
| DYNAMIC_ROUTER_cap6c | ALWAYS_SINGLES_TAKER | -1.2 | [-4.7, 1.3] | 0.7530 | 0.9890 | False |
| DYNAMIC_ROUTER_cap8c | ALWAYS_RFQ | 144.3 | [81.9, 210.9] | 0.0000 | 0.0000 | True |
| DYNAMIC_ROUTER_cap8c | ALWAYS_SINGLES_TAKER | -1.2 | [-4.7, 1.3] | 0.7530 | 0.9890 | False |
| DYNAMIC_ROUTER_cap12c | ALWAYS_RFQ | 143.9 | [81.8, 210.7] | 0.0000 | 0.0000 | True |
| DYNAMIC_ROUTER_cap12c | ALWAYS_SINGLES_TAKER | -1.6 | [-4.7, 0.2] | 0.8740 | 0.9890 | False |
| DYNAMIC_ROUTER_cap18c | ALWAYS_RFQ | 143.9 | [81.8, 210.7] | 0.0000 | 0.0000 | True |
| DYNAMIC_ROUTER_cap18c | ALWAYS_SINGLES_TAKER | -1.6 | [-4.7, 0.2] | 0.8740 | 0.9890 | False |
| DYNAMIC_ROLLOVER_cap4c | ALWAYS_RFQ | 126.5 | [61.6, 201.7] | 0.0000 | 0.0000 | True |
| DYNAMIC_ROLLOVER_cap4c | ALWAYS_SINGLES_TAKER | -19.0 | [-37.7, 4.2] | 0.8799 | 0.9890 | False |
| DYNAMIC_ROLLOVER_cap6c | ALWAYS_RFQ | 128.6 | [62.9, 202.4] | 0.0000 | 0.0000 | True |
| DYNAMIC_ROLLOVER_cap6c | ALWAYS_SINGLES_TAKER | -16.9 | [-35.2, 4.2] | 0.8799 | 0.9890 | False |
| DYNAMIC_ROLLOVER_cap8c | ALWAYS_RFQ | 134.0 | [65.6, 215.8] | 0.0000 | 0.0000 | True |
| DYNAMIC_ROLLOVER_cap8c | ALWAYS_SINGLES_TAKER | -11.6 | [-31.7, 22.1] | 0.8008 | 0.9890 | False |
| DYNAMIC_ROLLOVER_cap12c | ALWAYS_RFQ | 131.9 | [64.8, 214.1] | 0.0000 | 0.0000 | True |
| DYNAMIC_ROLLOVER_cap12c | ALWAYS_SINGLES_TAKER | -13.6 | [-29.2, 11.6] | 0.8910 | 0.9890 | False |
| DYNAMIC_ROLLOVER_cap18c | ALWAYS_RFQ | 131.7 | [66.5, 205.6] | 0.0000 | 0.0000 | True |
| DYNAMIC_ROLLOVER_cap18c | ALWAYS_SINGLES_TAKER | -13.9 | [-25.6, 3.4] | 0.9570 | 0.9890 | False |

## 9. Historical F1/F2 season stress (NBA same-game K-leg tickets)

Same-game NBA K-leg tickets formed from fs_parlay_legs legs (first K legs per gid, sorted by leg_id). joint fair = product of leg fair (independence approximation); RFQ H predicted by fall-2026 execution model. Zero outcome leakage from test season; RFQ model uses no outcomes. Nov 28-29 excluded.

| Fold | K | tickets | days | range | mean fair joint | mean H_rfq pred | mean H_leg single | RFQ realized ROI | parallel singles ROI | rollover ROI | TOO_SHORT |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---|
| F1 | 2 | 439 | 162 | 2024-10-22..2025-04-13 | 0.24843 | 1.268 | 0.925 | -23.2% | -12.1% | -21.1% | False |
| F1 | 4 | 439 | 162 | 2024-10-22..2025-04-13 | 0.05983 | 0.952 | 0.924 | -20.9% | -11.2% | -50.2% | False |
| F1 | 10 | 439 | 162 | 2024-10-22..2025-04-13 | 0.00085 | 0.702 | 0.924 | -100.0% | -11.4% | -100.0% | False |
| F1 | 20 | 439 | 162 | 2024-10-22..2025-04-13 | 0.00000 | 0.645 | 0.922 | -100.0% | -12.4% | -100.0% | False |
| F2 | 2 | 435 | 161 | 2025-10-21..2026-04-12 | 0.24627 | 1.268 | 0.926 | -26.7% | -13.8% | -24.5% | False |
| F2 | 4 | 435 | 161 | 2025-10-21..2026-04-12 | 0.06074 | 0.951 | 0.926 | -6.1% | -14.9% | -41.1% | False |
| F2 | 10 | 435 | 161 | 2025-10-21..2026-04-12 | 0.00089 | 0.700 | 0.926 | -100.0% | -14.2% | -100.0% | False |
| F2 | 20 | 435 | 161 | 2025-10-21..2026-04-12 | 0.00000 | 0.644 | 0.924 | -100.0% | -12.4% | -100.0% | False |

Across both historical folds, decomposed parallel single-market legs beat the RFQ combo on realized ROI in 7 of 8 (fold, K) cells; the exception is F2 K=4 where RFQ is less negative. All modes remain negative at every K. At K=10 and K=20 no ticket hit in 439 sampled tickets per fold, so the RFQ ROI of -100% is mechanical, and K=2 is outside the RFQ fill support (rfq_fills has one K=2 fill), so H_rfq_pred>1 there is model extrapolation. Rollover is catastrophic at large K.

## 10. Verdict and confidence

**Verdict: NO EDGE** (`edge=False`, `deployable_fix=False`).

- Best non-baseline policy vs ALWAYS_RFQ: `DYNAMIC_ROUTER_cap4c` improvement 144.3c/$1 (CI [81.8, 210.5], p=0.0000).
- Same policy vs ALWAYS_SINGLES_TAKER: improvement -1.2c/$1 (CI [-5.5, 1.7], p=0.7020).
- Beats both baselines with 95% CI excluding 0: False
- Passes BH or Holm: True
- No adverse-selection collapse: False
- Positive post-fee ROI: False

**Why this is NO EDGE (not a DEPLOYABLE FIX):**
1. Decomposed single-market taker execution has far lower drag than RFQ fills (forward legs ~3.8c vs RFQ median 59.1c per $1) but still loses post-fee (-3.7% forward; -3.1% historical NBA 2025-26). No routed policy achieves positive post-fee ROI.
2. A dynamic router cannot beat ALWAYS_SINGLES_TAKER on drag by a CI- and multiplicity-supported margin: its single-mode drag floor is the same forward-leg drag, and RFQ is only cheaper when predicted H is near or above 1. Survivors in the multiplicity table are improvements vs ALWAYS_RFQ only, not vs ALWAYS_SINGLES_TAKER.
3. RFQ fill/fair is not a safety signal: settled tickets show 1 win(s) vs 8.09 fair-expected wins, and the high-H deficit CI includes/does not improve. Tight floors shrink fills and do not remove toxicity.
4. Rollover decomposition compounds fees to catastrophic drag for large K (median RFQ K=31), so singles only look competitive under parallel staking, which changes the payoff from all-legs-must-win to per-leg exposure.

### Sensitivity: `rfq_fills.csv`-only window (2026-11-25..2026-12-16)
n=141, days=14 (2026-11-25..2026-12-16), TOO_SHORT=False.

| Policy | n routed | fill rate | days routed | mean drag c/$1 | ROI proxy |
|---|---:|---:|---:|---:|---:|
| ALWAYS_RFQ | 141 | 1.000 | 14 | 135.2 | -0.3540 |
| ALWAYS_SINGLES_TAKER | 141 | 1.000 | 14 | 3.2 | -0.0308 |
| RFQ_FLOOR_0.72 | 32 | 0.227 | 11 | 23.3 | -0.0965 |
| RFQ_FLOOR_0.78 | 27 | 0.191 | 9 | 25.1 | -0.0972 |
| RFQ_FLOOR_0.82 | 23 | 0.163 | 7 | 29.3 | -0.1142 |
| RFQ_FLOOR_0.86 | 21 | 0.149 | 7 | 26.9 | -0.0956 |
| RFQ_FLOOR_0.9 | 21 | 0.149 | 7 | 26.9 | -0.0956 |
| DYNAMIC_ROUTER_cap4c | 101 | 0.716 | 13 | 4.8 | -0.0364 |
| DYNAMIC_ROUTER_cap6c | 122 | 0.865 | 14 | 4.7 | -0.0377 |
| DYNAMIC_ROUTER_cap8c | 122 | 0.865 | 14 | 4.7 | -0.0377 |
| DYNAMIC_ROUTER_cap12c | 141 | 1.000 | 14 | 5.2 | -0.0430 |
| DYNAMIC_ROUTER_cap18c | 141 | 1.000 | 14 | 5.2 | -0.0430 |
| DYNAMIC_ROLLOVER_cap4c | 16 | 0.113 | 6 | 28.6 | -0.1910 |
| DYNAMIC_ROLLOVER_cap6c | 18 | 0.128 | 6 | 25.6 | -0.1717 |
| DYNAMIC_ROLLOVER_cap8c | 20 | 0.142 | 7 | 20.0 | -0.0577 |
| DYNAMIC_ROLLOVER_cap12c | 25 | 0.177 | 7 | 20.4 | -0.0768 |
| DYNAMIC_ROLLOVER_cap18c | 34 | 0.241 | 10 | 19.2 | -0.0926 |


### Confidence
- **verdict_NO_EDGE**: high
- **rfq_win_rate_shortfall_vs_fair**: moderate (116 settled tickets over 12 dates, 1 win vs 8.09 fair-expected, steep p_fair distribution)
- **singles_dominate_rfq_on_drag**: moderate (real forward asks; fair copied from ask and RFQ leg tickers absent so single cost is counterfactual)
- **no_router_passes_multiplicity**: high (OOS n=165, 18 dates, 30-test family; zero policies beat ALWAYS_SINGLES_TAKER and no survivor against it)
- **maker_mode_no_edge**: high (cites FBQ-217/FBQ-252 negative net adverse selection)

### Limitations
- Primary RFQ panel is small: 181 fills over 21 days (2026-10-21..12-16), 165 walk-forward OOS rows over 18 days, after excluding Nov 28-29. Settled outcomes exist only for 116 rows over 12 days (rfq_fills window), which is below 14 days (flagged TOO_SHORT). Per-cell n_days frequently drops below 14 (flagged TOO_SHORT).
- Forward single-market panel has ask == fair in 99.1% of rows, so its bid-ask spread is not observable; spread proxy comes from real_kalshi_combos leg ask/bid pairs and historical NBA ask-fair.
- RFQ fill records lack leg tickers; single-market counterfactual uses implied_leg_ask from fbq005 (derived) and K, not exact leg-by-leg quotes.
- Settled RFQ tickets show only 1 win in 107; win-rate adverse-selection estimates have wide uncertainty despite a large point deficit.
- Historical NBA tickets use product-of-leg-fair joint independence approximation; same-game correlations not modeled.
- Maker execution audit is a proxy calculation anchored to FBQ-217/FBQ-252 markouts, not a fresh fill-simulator.
